"""縮短的時間限制確實生效。CLI 不提供這些限制，測試由容器的 SSH 環境變數設定。"""

import pytest

from probes import (
    ENGINE_PORT, GATEWAY_PORT, clear_behaviour, clock, events, listening_ports, pids_named, send_signal,
    set_behaviour, wait_until_gone, watching_sigterm,
)
from risu_cli import risu, start_risu, ssh_options

# 斷言範圍的容許誤差（秒）。「早」是起點比限制實際起算晚一點；「晚」是指令收尾與排程的延遲。
_EVENT_EARLY = 0.5  # 起點是替身記下的事件
# 起點是輪詢看到的 SIGTERM。觀察者在 stop 之前就在看，看到的時間最多比送出晚一個輪詢間隔，量到的值偏短。
_SIGNAL_EARLY = 0.5
_LOAD_LATE = 12
_REPLY_LATEST = 9  # 回覆限制 4 秒的總上限，要低於沒有指定時的 10 秒請求逾時
_ENGINE_LATE = 10
_GATEWAY_LATE = 6  # 3 + 6 低於引擎那段的下限 9.5，兩個寬限時間用錯就會有一段失敗
_WORKER_LATE = 6

# llama.cpp 與 Basalt 各走一支部署腳本。
_BOTH_SCRIPTS = pytest.mark.parametrize(
    "engine, stand_in, model",
    [
        pytest.param("llama.cpp", "llama-server", "/models/local.gguf", id="llama.cpp"),
        pytest.param("basalt", "basalt", "/models/local.basalt", id="basalt"),
    ],
)


# 兩支腳本因為超過載入限制而放棄時的訊息。
_LOAD_GIVE_UP = {"llama.cpp": "就緒檢查逾時（4s）", "basalt": "等了 4 秒模型仍未載入完成"}


@_BOTH_SCRIPTS
def test_a_shortened_load_limit_is_obeyed(new_host, client_key, engine, stand_in, model):
    machine = new_host(environment={"RISU_LOAD_LIMIT_SECONDS": "4"})
    set_behaviour(machine.container, "never-listen")

    # 引擎永遠不監聽；不照限制做的話，指令會超過這裡的等待時間。
    run = start_risu("deploy", *ssh_options(machine, client_key), "--engine", engine, "--model-path", model)
    code, out, err = run.wait(40)
    ended = clock(machine.container)

    assert code == 1, out + err
    assert _LOAD_GIVE_UP[engine] in out + err, out + err
    (started,) = [e["time"] for e in events(machine.container, stand_in) if e["event"] == "started"]
    assert 4 - _EVENT_EARLY <= ended - started <= 4 + _LOAD_LATE, ended - started


def _verify_gives_up(container: str, host: list[str], stand_in: str, behaviour: str, streaming: bool) -> None:
    """讓替身拖住一種對話回覆後執行 verify；時間從替身收到該請求起算。"""
    set_behaviour(container, behaviour, "60")
    since = clock(container)
    code, out, err = start_risu("verify", *host).wait(40)
    ended = clock(container)

    assert code == 1, out + err
    (asked,) = [
        e["time"] for e in events(container, stand_in)
        if e["event"] == "chat" and e["stream"] == streaming and e["time"] > since
    ]
    assert 4 - _EVENT_EARLY <= ended - asked <= _REPLY_LATEST, ended - asked
    clear_behaviour(container, behaviour)


def _stop_while_paused(container: str, host: list[str], pid: int, until_gone: bool = False) -> float:
    """暫停一個程序後執行 stop，回傳從 SIGTERM 送達起的秒數。

    until_gone 為真時量到該程序結束（腳本在寬限後 SIGKILL 時用），否則量到指令結束。
    """
    send_signal(container, pid, "STOP")
    with watching_sigterm(container, pid) as sigterm_time:
        run = start_risu("stop", *host)
        try:
            asked = sigterm_time()
            ended = wait_until_gone(container, pid) if until_gone else None
            # 不斷言 exit status：停不下來時 stop 的結果由 T-0008 改定。
            run.wait(60)
            return (ended if until_gone else clock(container)) - asked
        finally:
            run.kill()
            send_signal(container, pid, "CONT")


@_BOTH_SCRIPTS
def test_shortened_reply_limit_and_grace_periods_are_obeyed(new_host, client_key, engine, stand_in, model):
    machine = new_host(environment={
        "RISU_REPLY_LIMIT_SECONDS": "4", "RISU_ENGINE_GRACE_SECONDS": "10", "RISU_GATEWAY_GRACE_SECONDS": "3",
        # llama.cpp 的部署腳本：主機設了 PYTHONSAFEPATH 時，manager.py 仍要匯入得到 limits.py。
        "PYTHONSAFEPATH": "1",
    })
    container, host = machine.container, ssh_options(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", engine, "--model-path", model)
    assert code == 0, out + err

    # 健康的 Deployment 之後才讓引擎延遲回覆。
    _verify_gives_up(container, host, stand_in, "reply-delay", streaming=False)
    if engine == "llama.cpp":
        # 這支腳本的 verify 接著送一個串流請求，它也照回覆限制。
        _verify_gives_up(container, host, stand_in, "stream-delay", streaming=True)

    # Basalt 的腳本在寬限後 SIGKILL，量到程序結束；另一支不 kill，量到指令結束。
    until_gone = engine == "basalt"

    # 停不下來的引擎：從 SIGTERM 送達起，等它的寬限時間。
    (engine_pid,) = pids_named(container, stand_in)
    elapsed = _stop_while_paused(container, host, engine_pid, until_gone)
    assert 10 - _SIGNAL_EARLY <= elapsed < 10 + _ENGINE_LATE, elapsed
    wait_until_gone(container, engine_pid)

    code, out, err = risu("restart", *host)
    assert code == 0, out + err

    # 停不下來的 Gateway。
    (gateway_pid,) = pids_named(container, "caddy*")
    elapsed = _stop_while_paused(container, host, gateway_pid, until_gone)
    assert 3 - _SIGNAL_EARLY <= elapsed < 3 + _GATEWAY_LATE, elapsed


def test_stop_kills_a_stuck_vllm_worker_after_the_worker_grace(new_host, client_key):
    # supervisor 的寬限時間在服務啟動時固定，所以要在 deploy 之前設定；引擎寬限要比它長。
    machine = new_host(environment={"RISU_VLLM_WORKER_GRACE_SECONDS": "4", "RISU_ENGINE_GRACE_SECONDS": "25"})
    container, host = machine.container, ssh_options(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", "vllm", "--model-path", "/models/local-transformers")
    assert code == 0, out + err

    (worker,) = pids_named(container, "vllm")
    send_signal(container, worker, "STOP")
    with watching_sigterm(container, worker) as sigterm_time:
        run = start_risu("stop", *host)
        try:
            asked = sigterm_time()
            elapsed = wait_until_gone(container, worker) - asked
            code, out, err = run.wait(60)
        finally:
            run.kill()
            send_signal(container, worker, "CONT")

    assert 4 - _SIGNAL_EARLY <= elapsed < 4 + _WORKER_LATE, elapsed
    assert code == 0, out + err
    assert not {ENGINE_PORT, GATEWAY_PORT} & set(listening_ports(container))

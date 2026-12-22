"""縮短的時間限制確實生效。CLI 不提供這些限制，測試由容器的 SSH 環境變數設定。"""

import pytest

from probes import (
    ENGINE_PORT, GATEWAY_PORT, clear_behaviour, clock, events, listening_ports, pids_named, send_signal,
    set_behaviour, wait_for_sigterm, wait_until_gone,
)
from risu_cli import risu, start_risu, target


@pytest.mark.parametrize(
    "engine, stand_in, model",
    [
        pytest.param("llama.cpp", "llama-server", "/models/local.gguf", id="llama.cpp"),
        pytest.param("basalt", "basalt", "/models/local.basalt", id="basalt"),
    ],
)
def test_a_shortened_load_limit_is_obeyed(new_host, client_key, engine, stand_in, model):
    machine = new_host(environment={"RISU_LOAD_LIMIT_SECONDS": "4"})
    set_behaviour(machine.container, "never-listen")

    # 引擎永遠不監聽；不照限制做的話，指令會超過這裡的等待時間。
    run = start_risu("deploy", *target(machine, client_key), "--engine", engine, "--model-path", model)
    code, out, err = run.wait(40)
    ended = clock(machine.container)

    assert code == 1, out + err
    (started,) = [e["time"] for e in events(machine.container, stand_in) if e["event"] == "started"]
    assert 4 - 0.5 <= ended - started <= 4 + 12, ended - started


def _stop_while_paused(container: str, host: list[str], pid: int) -> float:
    """暫停一個行程後執行 stop，回傳從 SIGTERM 送達到指令結束的秒數。"""
    send_signal(container, pid, "STOP")
    run = start_risu("stop", *host)
    try:
        asked = wait_for_sigterm(container, pid)
        # 不斷言 exit status：停不下來時 stop 的結果由 T-0008 改定。
        run.wait(60)
        return clock(container) - asked
    finally:
        run.kill()
        send_signal(container, pid, "CONT")


@pytest.mark.parametrize(
    "engine, stand_in, model",
    [
        pytest.param("llama.cpp", "llama-server", "/models/local.gguf", id="llama.cpp"),
        pytest.param("basalt", "basalt", "/models/local.basalt", id="basalt"),
    ],
)
def test_shortened_reply_limit_and_grace_periods_are_obeyed(new_host, client_key, engine, stand_in, model):
    machine = new_host(environment={
        "RISU_REPLY_LIMIT_SECONDS": "4", "RISU_ENGINE_GRACE_SECONDS": "7", "RISU_GATEWAY_GRACE_SECONDS": "3",
    })
    container, host = machine.container, target(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", engine, "--model-path", model)
    assert code == 0, out + err

    # 健康的 Deployment 之後才讓引擎延遲回覆；時間從引擎收到帶有效 Key 的對話請求起算。
    set_behaviour(container, "reply-delay", "60")
    since = clock(container)
    code, out, err = start_risu("verify", *host).wait(40)
    ended = clock(container)

    assert code == 1, out + err
    (asked,) = [e["time"] for e in events(container, stand_in) if e["event"] == "chat" and e["time"] > since]
    assert 4 - 0.5 <= ended - asked <= 4 + 12, ended - asked

    clear_behaviour(container, "reply-delay")

    # 停不下來的引擎：從 SIGTERM 送達起，等它的寬限時間。
    (engine_pid,) = pids_named(container, stand_in)
    elapsed = _stop_while_paused(container, host, engine_pid)
    assert 7 - 1 <= elapsed < 7 + 10, elapsed
    wait_until_gone(container, engine_pid)

    code, out, err = risu("restart", *host)
    assert code == 0, out + err

    # 停不下來的 Gateway：上限比引擎那段的下限低，兩個寬限時間用錯就會有一段失敗。
    (gateway_pid,) = pids_named(container, "caddy*")
    elapsed = _stop_while_paused(container, host, gateway_pid)
    assert 3 - 1 <= elapsed < 3 + 3, elapsed


def test_stop_kills_a_stuck_vllm_worker_after_the_worker_grace(new_host, client_key):
    # supervisor 的寬限時間在服務啟動時固定，所以要在 deploy 之前設定；引擎寬限要比它長。
    machine = new_host(environment={"RISU_VLLM_WORKER_GRACE_SECONDS": "4", "RISU_ENGINE_GRACE_SECONDS": "25"})
    container, host = machine.container, target(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", "vllm", "--model-path", "/models/local-transformers")
    assert code == 0, out + err

    (worker,) = pids_named(container, "vllm")
    send_signal(container, worker, "STOP")
    run = start_risu("stop", *host)
    try:
        asked = wait_for_sigterm(container, worker)
        elapsed = wait_until_gone(container, worker) - asked
        code, out, err = run.wait(60)
    finally:
        run.kill()
        send_signal(container, worker, "CONT")

    assert 4 - 1 <= elapsed < 4 + 6, elapsed
    assert code == 0, out + err
    assert not {ENGINE_PORT, GATEWAY_PORT} & set(listening_ports(container))

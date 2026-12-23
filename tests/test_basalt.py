"""Basalt 的部署路徑：真的 sshd、真的 Caddy 與 uv，Basalt 本體是替身。

這裡驗證的是 RISU 自己的部署腳本與 Gateway 設定；真正的 Basalt 需要 Blackwell GPU，
只能在實機上驗證。
"""

import re
import socket
import time
import urllib.error
import urllib.request

from probes import (
    ENGINE_PORT, clock, events, in_host, listening_ports, loaded_model, pids_named, set_behaviour, shows_no_key,
)
from risu_cli import risu, start_risu, ssh_options


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def listening(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def models_status(port: int, key: str) -> int | None:
    """從這台電腦呼叫 /v1/models；tunnel 還沒開好時重試。"""
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/models", headers={"Authorization": f"Bearer {key}"}
    )
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            time.sleep(0.5)
    return None


def test_a_local_model_is_verified_and_reached_through_a_tunnel_until_ctrl_c(new_host, client_key):
    machine = new_host()
    host = ssh_options(machine, client_key)

    code, out, err = risu(
        "deploy", *host, "--engine", "basalt", "--model-path", "/models/local.basalt", "--name", "demo"
    )
    assert code == 0, out + err
    # /health 是公開路由，部署時查它不帶 Key。
    health = [e["authorization"] for e in events(machine.container, "basalt") if e["event"] == "health"]
    assert health and not any(health), health

    code, out, err = risu("key", *host)
    assert code == 0, err
    key = out.strip()
    assert key.startswith("sk-risu-") and len(key) == len("sk-risu-") + 64

    assert loaded_model(machine.container, "basalt", key) == ("demo", "/models/local.basalt")

    code, out, err = risu("verify", *host)
    assert code == 0, out + err

    # 經 SSH tunnel 從 Operator 的電腦呼叫 API，再以 Ctrl+C 結束。
    local = free_port()
    tunnel = start_risu("tunnel", *host, "--local-port", str(local))
    try:
        assert models_status(local, key) == 200, tunnel.output()
        tunnel.interrupt()
        code, out, err = tunnel.wait(30)
    finally:
        tunnel.kill()
    assert code == 0, out + err
    assert shows_no_key(out + err, key), out + err
    assert not listening(local)


_CADDY_ARCHIVE = "/workspace/basalt-llm/cache/caddy_2.11.9_linux_amd64.tar.gz"


def test_a_damaged_caddy_archive_is_not_installed(new_host, client_key):
    machine = new_host()
    name = machine.container

    def size_and_hash() -> tuple[bytes, bytes]:
        return in_host(name, "stat", "-c", "%s", _CADDY_ARCHIVE), in_host(name, "sha256sum", _CADDY_ARCHIVE)

    size, digest = size_and_hash()
    # 改寫 gzip 標頭的時間欄位（第 5 到第 8 byte）：壓縮檔仍解得開，只有雜湊對不上。
    damage = f"printf '\\336\\255\\276\\357' | dd of={_CADDY_ARCHIVE} bs=1 seek=4 conv=notrunc status=none"
    in_host(name, "sh", "-c", damage)
    damaged_size, damaged_digest = size_and_hash()
    assert damaged_size == size and damaged_digest != digest

    code, out, err = risu(
        "deploy", *ssh_options(machine, client_key), "--engine", "basalt", "--model-path", "/models/local.basalt"
    )

    # 容器解析不到公開的網域名稱，所以沒有新的下載能取代這個壓縮檔。
    assert code == 1, out + err
    # 確實走到安裝 Caddy 的步驟才失敗，壓縮檔仍是被改過的那一份。
    assert "準備 Caddy" in out + err, out + err
    assert "快取檔的 SHA-256 不符" in out + err, out + err
    assert size_and_hash() == (damaged_size, damaged_digest)
    assert in_host(name, "ls", "-A", "/workspace/basalt-llm/bin") == b""


def test_stop_does_not_wait_for_ended_processes_that_nobody_collects(new_host, client_key):
    # PID 1 是 sleep，不回收子程序：結束的服務程序會一直留在 /proc。
    machine = new_host(command=("sh", "-c", "/usr/sbin/sshd -D -e & exec sleep infinity"))
    host = ssh_options(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", "basalt", "--model-path", "/models/local.basalt")
    assert code == 0, out + err
    (engine,) = pids_named(machine.container, "basalt")
    (gateway,) = pids_named(machine.container, "caddy*")

    code, out, err = start_risu("stop", *host).wait(20)

    assert code == 0, out + err
    for pid in (engine, gateway):
        assert b"Z (zombie)" in in_host(machine.container, "grep", "^State", f"/proc/{pid}/status")


def test_stop_waits_until_an_engine_that_is_still_ending_has_ended(new_host, client_key):
    machine = new_host()
    # 收到 SIGTERM 後主執行緒先結束，其他執行緒繼續監聽 4 秒。
    set_behaviour(machine.container, "linger", "4")
    host = ssh_options(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", "basalt", "--model-path", "/models/local.basalt")
    assert code == 0, out + err

    code, out, err = risu("stop", *host)
    # 緊接著 stop 取時間，中間不做別的事。
    ended = clock(machine.container)

    assert code == 0, out + err
    (ending,) = [e["time"] for e in events(machine.container, "basalt") if e["event"] == "ending"]
    assert 4 <= ended - ending < 30, ended - ending
    assert ENGINE_PORT not in listening_ports(machine.container)


_ENGINE_PIDFILE = "/workspace/basalt-llm/run/basalt.pid"


def test_an_unusable_process_record_never_reaches_another_process(new_host, client_key):
    machine = new_host(environment={"RISU_ENGINE_GRACE_SECONDS": "3"})
    name, host = machine.container, ssh_options(machine, client_key)
    code, out, err = risu("deploy", *host, "--engine", "basalt", "--model-path", "/models/local.basalt")
    assert code == 0, out + err
    code, out, err = risu("stop", *host)
    assert code == 0, out + err

    # 不是 RISU 啟動的程序，參數裡有 basalt；收到 SIGTERM 會記下來，不結束。
    other = int(in_host(name, "sh", "-c", """
        bash -c 'trap "echo TERM >> /tmp/other.log" TERM; while :; do sleep 0.2; done' basalt >/dev/null 2>&1 &
        echo $!
    """))
    # 每一項是在 pidfile 的位置放東西的指令與它從 stdin 讀的內容；FIFO 沒有寫入端。
    write = 'cat > "$1"'
    records = [
        (write, f"{other}\n{other}\n"), (write, "0\n"), (write, ""), (write, f"{other}\0text"), ('mkfifo "$1"', ""),
    ]
    for make, content in records:
        record = (make, content)
        in_host(name, "sh", "-c", f'rm -f "$1"; {make}', "sh", _ENGINE_PIDFILE, input=content.encode())

        # 時限短：讀紀錄的指令停住時很快就失敗。
        code, out, err = start_risu("status", *host).wait(40)
        assert code == 0, (record, out + err)
        assert re.search(r"^basalt: stopped\b", out + err, re.MULTILINE), (record, out + err)

        code, out, err = start_risu("stop", *host).wait(40)
        assert code == 0, (record, out + err)
        assert b"basalt.pid" not in in_host(name, "ls", "/workspace/basalt-llm/run"), record
        # 沒有收到訊號，而且還在執行。
        state = in_host(name, "sh", "-c", 'cat /tmp/other.log 2>/dev/null; kill -0 "$1" && echo alive', "sh", str(other))
        assert state == b"alive\n", (record, state)

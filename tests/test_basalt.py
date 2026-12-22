"""Basalt 的部署路徑：真的 sshd、真的 Caddy 與 uv（由部署腳本下載），Basalt 本體是替身。

這裡驗證的是 RISU 自己的部署腳本與 Gateway 設定；真正的 Basalt 需要 Blackwell GPU，
只能在實機上驗證。
"""

import socket
import subprocess
import time
import urllib.error
import urllib.request

from test_cli import risu, target


def remote_status(container: str, *curl_args: str) -> str:
    result = subprocess.run(
        ["docker", "exec", container, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", *curl_args],
        capture_output=True,
    )
    return result.stdout.decode()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_basalt_deployment_end_to_end(host_b, client_key):
    host = target(host_b, client_key)

    code, out, err = risu(
        "deploy", *host, "--engine", "basalt", "--model-path", "/models/fake.basalt",
        "--name", "demo",
    )
    assert code == 0, err
    key = [line for line in out.splitlines() if line.startswith("sk-risu-")][-1]
    assert len(key) == len("sk-risu-") + 64

    # Gateway 在 18081：沒有 Key 是 401，Key 正確才轉給只綁 loopback 的 Basalt。
    gateway = "http://127.0.0.1:18081"
    assert remote_status(host_b.container, f"{gateway}/v1/models") == "401"
    assert remote_status(host_b.container, "-H", "Authorization: Bearer wrong", f"{gateway}/v1/models") == "401"
    assert remote_status(host_b.container, "-H", f"Authorization: Bearer {key}", f"{gateway}/v1/models") == "200"
    # Gateway 只放行三條 API 路徑。
    assert remote_status(host_b.container, "-H", f"Authorization: Bearer {key}", f"{gateway}/health") == "404"

    code, out, _ = risu("key", *host)
    assert (code, out.strip()) == (0, key)

    code, _, err = risu("status", *host)
    assert code == 0
    assert "basalt: running" in err and "caddy: running" in err and "模型：demo" in err

    code, _, err = risu("verify", *host)
    assert code == 0, err

    # 經 SSH tunnel 從 Operator 的電腦呼叫 API。
    local = free_port()
    tunnel = subprocess.Popen(
        ["uv", "run", "risu", "tunnel", *host, "--local-port", str(local)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{local}/v1/models", headers={"Authorization": f"Bearer {key}"}
        )
        deadline = time.monotonic() + 30
        status = None
        while time.monotonic() < deadline and status is None:
            try:
                with urllib.request.urlopen(request, timeout=5) as response:
                    status = response.status
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                time.sleep(0.5)
        assert status == 200
    finally:
        tunnel.kill()
        tunnel.wait()

    code, _, _ = risu("stop", *host)
    assert code == 0
    code, _, err = risu("status", *host)
    assert "basalt: stopped" in err and "caddy: stopped" in err

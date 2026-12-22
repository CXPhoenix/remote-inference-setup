"""在部署用容器裡查看實際狀態：port、Gateway 的回應與引擎載入的模型。"""

import json
import subprocess

ENGINE_PORT, GATEWAY_PORT = 18080, 18081


def in_host(container: str, *command: str) -> bytes:
    return subprocess.run(
        ["docker", "exec", container, *command], capture_output=True, check=True, timeout=60
    ).stdout


def gateway_status(container: str, path: str, key: str | None = None) -> str:
    """經 Gateway 送一個 GET，回傳 HTTP status。"""
    auth = ["-H", f"Authorization: Bearer {key}"] if key else []
    url = f"http://127.0.0.1:{GATEWAY_PORT}{path}"
    return in_host(
        container, "curl", "-s", "--max-time", "20", "-o", "/dev/null", "-w", "%{http_code}", *auth, url
    ).decode()


def get_json(container: str, port: int, path: str, key: str) -> dict:
    url = f"http://127.0.0.1:{port}{path}"
    return json.loads(
        in_host(container, "curl", "-sS", "--max-time", "20", "-H", f"Authorization: Bearer {key}", url)
    )


def loaded_model(container: str, engine: str, key: str) -> tuple[str, str]:
    """引擎回報的 API 模型名稱與載入路徑。"""
    if engine == "vllm":
        # vLLM 自己的 port 要內部金鑰；Gateway 的模型清單原樣帶出 root。
        (model,) = get_json(container, GATEWAY_PORT, "/v1/models", key)["data"]
        return model["id"], model["root"]
    props = get_json(container, ENGINE_PORT, "/props", key)
    return props["model_alias"], props["model_path"]


def listening_ports(container: str) -> set[int]:
    table = in_host(container, "cat", "/proc/net/tcp", "/proc/net/tcp6").decode()
    rows = (line.split() for line in table.splitlines())
    return {int(row[1].rsplit(":", 1)[1], 16) for row in rows if row[3] == "0A"}


def point_main(container: str, commit: str) -> None:
    """讓模型下載站替身的 main 指向指定的 commit。"""
    in_host(container, "sh", "-c", 'echo "$1" > /opt/risu-test/hub/main', "sh", commit)

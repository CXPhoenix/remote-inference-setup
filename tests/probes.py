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


_BEHAVIOUR = "/opt/risu-test/behaviour"


def set_behaviour(container: str, name: str, value: str = "") -> None:
    """設定引擎替身的行為檔（never-listen、reply-delay）。"""
    in_host(container, "sh", "-c", 'printf %s "$1" > "$2"', "sh", value, f"{_BEHAVIOUR}/{name}")


def clear_behaviour(container: str, name: str) -> None:
    in_host(container, "rm", "-f", f"{_BEHAVIOUR}/{name}")


def events(container: str, stand_in: str) -> list[dict]:
    """引擎替身的事件紀錄；stand_in 是 llama-server、vllm 或 basalt。"""
    log = in_host(container, "cat", f"/opt/risu-test/log/{stand_in}.jsonl").decode()
    return [json.loads(line) for line in log.splitlines()]


def clock(container: str) -> float:
    """容器裡現在的 monotonic clock 秒數，和事件紀錄用同一個時鐘。"""
    return float(in_host(container, "python3", "-c", "import time; print(time.monotonic())"))


def point_main(container: str, commit: str) -> None:
    """讓模型下載站替身的 main 指向指定的 commit。"""
    in_host(container, "sh", "-c", 'echo "$1" > /opt/risu-test/hub/main', "sh", commit)


def pids_named(container: str, name: str) -> list[int]:
    """行程名稱（comm）符合 name（可用 shell 萬用字元）的 PID。"""
    script = 'for p in /proc/[0-9]*; do case $(cat $p/comm 2>/dev/null) in $1) echo ${p#/proc/};; esac; done'
    return [int(pid) for pid in in_host(container, "sh", "-c", script, "sh", name).split()]


def send_signal(container: str, pid: int, name: str) -> None:
    """送訊號；行程已經不在也算成功。"""
    in_host(container, "sh", "-c", 'kill -"$1" "$2" 2>/dev/null || true', "sh", name, str(pid))


# 等到行程結束，或（term）SIGTERM 在它身上等待處理；印出當時的 monotonic clock。
_WAIT_PROCESS = """
import sys, time
pid, event = sys.argv[1:]
while True:
    try:
        with open(f"/proc/{pid}/status") as file:
            status = dict(line.split(":", 1) for line in file)
    except (FileNotFoundError, ProcessLookupError):
        break
    if status["State"].strip().startswith("Z"):
        break
    if event == "term" and any(int(status[key], 16) >> 14 & 1 for key in ("SigPnd", "ShdPnd")):
        break
    time.sleep(0.05)
print(time.monotonic())
"""


def wait_for_sigterm(container: str, pid: int) -> float:
    """暫停中的行程收到 SIGTERM（或已經結束）時的時間。"""
    return float(in_host(container, "python3", "-c", _WAIT_PROCESS, str(pid), "term"))


def wait_until_gone(container: str, pid: int) -> float:
    """行程結束（或只剩未回收的紀錄）時的時間。"""
    return float(in_host(container, "python3", "-c", _WAIT_PROCESS, str(pid), "gone"))

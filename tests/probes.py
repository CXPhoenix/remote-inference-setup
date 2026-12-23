"""在部署用容器裡查看實際狀態：port、Gateway 的回應與引擎載入的模型。"""

import json
import subprocess
from contextlib import contextmanager

ENGINE_PORT, GATEWAY_PORT = 18080, 18081


def in_host(container: str, *command: str, input: bytes | None = None) -> bytes:
    options = [] if input is None else ["-i"]
    return subprocess.run(
        ["docker", "exec", *options, container, *command],
        input=input, capture_output=True, check=True, timeout=60,
    ).stdout


def _curl(container: str, key: str | None, *arguments: str) -> bytes:
    """容器裡的 curl。Key 由 stdin 傳入（-H @-），不出現在任何程序的參數裡。

    一律直連，不讀容器裡的 ~/.curlrc：探測要看的是服務本身。
    """
    curl = ("curl", "-q", "--noproxy", "*")
    if key is None:
        return in_host(container, *curl, *arguments)
    header = f"Authorization: Bearer {key}\n".encode()
    return in_host(container, *curl, "-H", "@-", *arguments, input=header)


def gateway_status(container: str, path: str, key: str | None = None) -> str:
    """經 Gateway 送一個 GET，回傳 HTTP status。"""
    url = f"http://127.0.0.1:{GATEWAY_PORT}{path}"
    return _curl(
        container, key, "-s", "--max-time", "20", "-o", "/dev/null", "-w", "%{http_code}", url
    ).decode()


def get_json(container: str, port: int, path: str, key: str) -> dict:
    url = f"http://127.0.0.1:{port}{path}"
    return json.loads(_curl(container, key, "-sS", "--max-time", "20", url))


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


# 秘密由 stdin 讀入，不出現在任何參數裡。
_FILES_HOLDING = """
import json, os, stat, sys

secrets = [secret.encode() for secret in json.load(sys.stdin)]
overlap = max(map(len, secrets)) - 1


def holds(path):
    with open(path, "rb") as file:
        tail = b""
        while chunk := file.read(1 << 20):
            data = tail + chunk
            if any(secret in data for secret in secrets):
                return True
            tail = data[-overlap:]
    return False


def fail(error):
    raise error


found = {}
for folder, folders, files in os.walk("/", onerror=fail):
    if folder == "/":
        folders[:] = [name for name in folders if name not in ("proc", "sys")]
    for name in files:
        path = os.path.join(folder, name)
        info = os.lstat(path)
        if stat.S_ISREG(info.st_mode) and holds(path):
            found[path] = (stat.S_IMODE(info.st_mode), info.st_uid)
print(json.dumps(found))
"""


def files_holding(container: str, secrets: list[str]) -> dict[str, tuple[int, int]]:
    """容器裡內容含任一秘密的檔案：路徑對應 (權限, uid)。

    只看一般檔案，略過 /proc 與 /sys。讀不到的檔案是錯誤。
    """
    assert all(secrets), "要找的秘密不可以是空的"
    output = in_host(container, "python3", "-c", _FILES_HOLDING, input=json.dumps(secrets).encode())
    return {path: tuple(held) for path, held in json.loads(output).items()}


_BEHAVIOUR = "/opt/risu-test/behaviour"


def set_behaviour(container: str, name: str, value: str = "") -> None:
    """設定引擎替身或下載站替身的行為檔；可用的名稱見 tests/README.md。"""
    in_host(container, "sh", "-c", 'printf %s "$1" > "$2"', "sh", value, f"{_BEHAVIOUR}/{name}")


def clear_behaviour(container: str, name: str) -> None:
    in_host(container, "rm", "-f", f"{_BEHAVIOUR}/{name}")


def events(container: str, stand_in: str) -> list[dict]:
    """替身的事件紀錄；stand_in 是 llama-server、vllm、basalt、hub 或 recorder。"""
    log = in_host(container, "cat", f"/opt/risu-test/log/{stand_in}.jsonl").decode()
    return [json.loads(line) for line in log.splitlines()]


def clock(container: str) -> float:
    """容器裡現在的 monotonic clock 秒數，和事件紀錄用同一個時鐘。"""
    return float(in_host(container, "python3", "-c", "import time; print(time.monotonic())"))


def point_main(container: str, commit: str) -> None:
    """讓模型下載站替身的 main 指向指定的 commit。"""
    in_host(container, "sh", "-c", 'echo "$1" > /opt/risu-test/hub/main', "sh", commit)


def pids_named(container: str, name: str) -> list[int]:
    """程序名稱（comm）符合 name（可用 shell 萬用字元）的 PID。"""
    script = 'for p in /proc/[0-9]*; do case $(cat $p/comm 2>/dev/null) in $1) echo ${p#/proc/};; esac; done'
    return [int(pid) for pid in in_host(container, "sh", "-c", script, "sh", name).split()]


def send_signal(container: str, pid: int, name: str) -> None:
    """送訊號；程序已經不在也算成功。"""
    in_host(container, "sh", "-c", 'kill -"$1" "$2" 2>/dev/null || true', "sh", name, str(pid))


# 等到程序結束，或（term）SIGTERM 在它身上等待處理；印出當時的 monotonic clock。
_WAIT_PROCESS = """
import sys, time
pid, event = sys.argv[1:]
if event == "term":
    # 之後才可以送訊號：這裡開始已經在看。
    print("ready", flush=True)
while True:
    try:
        with open(f"/proc/{pid}/status") as file:
            status = dict(line.split(":", 1) for line in file)
    except (FileNotFoundError, ProcessLookupError):
        break
    # Z 只表示主執行緒結束；只剩一條執行緒才是整個程序結束。
    if status["State"].strip().startswith("Z") and int(status["Threads"]) == 1:
        break
    if event == "term" and any(int(status[key], 16) >> 14 & 1 for key in ("SigPnd", "ShdPnd")):
        break
    time.sleep(0.05)
print(time.monotonic())
"""


@contextmanager
def watching_sigterm(container: str, pid: int):
    """看著暫停中的程序收到 SIGTERM。進入時觀察者已經就緒，之後才執行會送訊號的指令。

    給出的函式回傳看到 SIGTERM（或程序已經結束）時的時間。
    """
    # 容器裡的 timeout 讓觀察者一定會結束，讀它的輸出也就不會一直等。
    command = ["docker", "exec", container, "timeout", "90", "python3", "-c", _WAIT_PROCESS, str(pid), "term"]
    watcher = subprocess.Popen(command, stdout=subprocess.PIPE)
    try:
        assert watcher.stdout.readline() == b"ready\n", "觀察者沒有就緒"
        yield lambda: float(watcher.communicate(timeout=100)[0])
    finally:
        watcher.kill()
        watcher.wait(10)
        watcher.stdout.close()


def wait_until_gone(container: str, pid: int) -> float:
    """程序結束時的時間：/proc 裡沒有它，或狀態是 Z 且只剩一條執行緒（未回收的紀錄）。"""
    return float(in_host(container, "python3", "-c", _WAIT_PROCESS, str(pid), "gone"))

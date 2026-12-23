"""看容器裡的程序拿到什麼：每一次 exec 的紀錄，以及某一刻所有程序的快照。"""

import json
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from probes import in_host
from risu.transport import SshTransport

_TRACER = Path(__file__).parent / "stand_ins" / "exec_tracer.py"
_WAIT_SECONDS = 15


@dataclass(frozen=True)
class Exec:
    pid: int
    args: tuple[str, ...]
    environment: dict[str, str]
    # exec 當時的容器 monotonic clock；快照裡的程序是 None。
    time: float | None = None


def _exec(line: dict) -> Exec:
    return Exec(line["pid"], tuple(line["args"]), line["environment"], line.get("time"))


class _Recording:
    def __init__(self, process: subprocess.Popen, output: Path, transport: SshTransport) -> None:
        self._process, self._output, self._transport = process, output, transport

    def lines(self) -> list[dict]:
        # 最後一行可能還沒寫完，不讀它。
        complete = self._output.read_bytes().split(b"\n")[:-1]
        return [json.loads(line) for line in complete]

    def wait_for(self, found) -> list[dict]:
        deadline = time.monotonic() + _WAIT_SECONDS
        while time.monotonic() < deadline:
            lines = self.lines()
            if found(lines):
                return lines
            assert self._process.poll() is None, "exec 紀錄工具已經結束"
            time.sleep(0.1)
        raise AssertionError(f"exec 紀錄工具 {_WAIT_SECONDS} 秒內沒有記到預期的內容")

    def finish(self) -> list[Exec]:
        """經 SSH 執行一個記號指令，回傳它之前的所有 exec。"""
        marker = f"risu-marker-{uuid.uuid4().hex}"
        result = self._transport.run_script(f"/bin/true {marker}\n")
        assert result.exit_status == 0, result.stderr
        lines = self.wait_for(lambda seen: any(marker in line.get("args", ()) for line in seen))
        assert self._process.poll() is None, "exec 紀錄工具已經結束"
        errors = [line["error"] for line in lines if "error" in line]
        assert not errors, errors
        execs = [_exec(line) for line in lines if "args" in line]
        last = next(i for i, e in enumerate(execs) if marker in e.args)
        return execs[:last]


@contextmanager
def recording_execs(machine, client_key):
    """紀錄 sshd 之後每一個子孫程序的 exec；容器要用 `--cap-add SYS_PTRACE` 開。"""
    transport = SshTransport(
        "127.0.0.1", port=machine.port, username="root",
        identity=client_key, known_hosts=machine.known_hosts,
    )
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        output = Path(folder, "execs")
        command = ["docker", "exec", "-i", machine.container, "python3", "-", "1"]
        with output.open("wb") as out:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=out)
        recording = _Recording(process, output, transport)
        try:
            process.stdin.write(_TRACER.read_bytes())
            process.stdin.close()
            (ready, *_) = recording.wait_for(bool)
            try:
                yield recording
            finally:
                # 結束 docker exec 不會結束容器裡的程序，要另外結束它。
                in_host(machine.container, "kill", str(ready["tracer"]))
        finally:
            process.kill()
            process.wait(10)


_SNAPSHOT = """
import json, os

def fields(pid, name):
    with open(f"/proc/{pid}/{name}", "rb") as file:
        return [field.decode("utf-8", "replace") for field in file.read().split(b"\\0") if field]

for pid in os.listdir("/proc"):
    if not pid.isdigit() or int(pid) == os.getpid():
        continue
    try:
        args = fields(pid, "cmdline")
        if not args:
            continue
        environment = dict(entry.partition("=")[::2] for entry in fields(pid, "environ"))
    except (FileNotFoundError, ProcessLookupError):
        continue
    print(json.dumps({"pid": int(pid), "args": args, "environment": environment}))
"""


def snapshot(container: str) -> list[Exec]:
    """容器裡現在的所有程序。剛好結束的略過；其他讀取錯誤讓測試失敗。"""
    output = in_host(container, "python3", "-", input=_SNAPSHOT.encode())
    return [_exec(json.loads(line)) for line in output.splitlines()]

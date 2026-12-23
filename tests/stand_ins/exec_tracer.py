"""在容器裡跟著一個 PID 與它之後的所有子孫，把每一次 exec 的時間、參數與環境變數印成一行 JSON。

經 stdin 交給 `python3 - <PID>` 執行，不在容器裡留下檔案。需要 CAP_SYS_PTRACE。
"""

import ctypes
import json
import os
import signal
import sys
import time

_CONT, _SEIZE, _LISTEN = 7, 0x4206, 0x4208
# fork、vfork、clone 與 exec 事件。不設 EXITKILL：本程式結束時，被跟著的程序照常執行。
_EVENT_EXEC = 4
_OPTIONS = sum(1 << event for event in (1, 2, 3, _EVENT_EXEC))
_EVENT_STOP = 128
_GROUP_STOPS = (signal.SIGSTOP, signal.SIGTSTP, signal.SIGTTIN, signal.SIGTTOU)
_WALL = 0x40000000

_libc = ctypes.CDLL(None, use_errno=True)
_libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
_libc.ptrace.restype = ctypes.c_long


def say(line):
    print(json.dumps(line), flush=True)


def read_fields(pid, name):
    with open(f"/proc/{pid}/{name}", "rb") as file:
        return [field.decode("utf-8", "replace") for field in file.read().split(b"\0") if field]


def note(pid):
    try:
        args = read_fields(pid, "cmdline")
        environment = dict(entry.partition("=")[::2] for entry in read_fields(pid, "environ"))
    except OSError as error:
        return say({"error": f"PID {pid}：{error}"})
    # 容器的 monotonic clock，和事件紀錄用同一個時鐘。
    say({"pid": pid, "time": time.monotonic(), "args": args, "environment": environment})


def main(target):
    if _libc.ptrace(_SEIZE, target, None, _OPTIONS) != 0:
        sys.exit(f"無法跟著 PID {target}：{os.strerror(ctypes.get_errno())}")
    say({"ready": True, "tracer": os.getpid()})
    while True:
        pid, status = os.waitpid(-1, _WALL)
        if not os.WIFSTOPPED(status):
            continue
        event, stopped_by = status >> 16, os.WSTOPSIG(status)
        if event == _EVENT_EXEC:
            note(pid)
        if event == _EVENT_STOP and stopped_by in _GROUP_STOPS:
            _libc.ptrace(_LISTEN, pid, None, None)
        else:
            # 只有送達中的訊號原樣傳下去。
            _libc.ptrace(_CONT, pid, None, stopped_by if event == 0 else 0)


main(int(sys.argv[1]))

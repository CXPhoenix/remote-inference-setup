"""以子程序執行安裝後的 risu 指令。"""

import ctypes
import os
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

# 直接執行安裝好的指令，中間不經過 uv run。
_RISU = shutil.which("risu", path=sysconfig.get_path("scripts"))
TIME_LIMIT_SECONDS = 120

# Windows 沒有 SIGINT 可送：由另一個程序接上目標的 console 送出 Ctrl+C，測試自己的 console 不受影響。
_SEND_CTRL_C = """
import ctypes, sys, time
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.FreeConsole()
if not kernel32.AttachConsole(int(sys.argv[1])):
    sys.exit(ctypes.get_last_error())
kernel32.SetConsoleCtrlHandler(None, True)
kernel32.GenerateConsoleCtrlEvent(0, 0)
time.sleep(0.5)
"""


def ssh_options(host, client_key) -> list[str]:
    return [
        "root@127.0.0.1",
        "--port",
        str(host.port),
        "--identity",
        str(client_key),
        "--known-hosts",
        str(host.known_hosts),
    ]


def command_words(host, client_key, name: str, *chosen: str) -> list[str]:
    """risu 訊息裡應該給出的指令（不含程式名稱）拆成的字詞：同一組連線參數，加上 chosen。"""
    return [
        name, "root@127.0.0.1", "-p", str(host.port), "-i", str(client_key),
        "--known-hosts", str(host.known_hosts), *chosen,
    ]


def _environment(extra: dict[str, str] | None) -> dict[str, str]:
    # 開發者自己的 Hugging Face token 不帶進測試；測試需要時自己給假的。
    hidden = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
    inherited = {k: v for k, v in os.environ.items() if k.upper() not in hidden}
    return {**inherited, "PYTHONUTF8": "1", **(extra or {})}


class Risu:
    """一個執行中的 risu。輸出寫到暫存檔，留下來的子程序不會讓讀取端卡住。"""

    def __init__(self, args: tuple[str, ...], env: dict[str, str] | None) -> None:
        assert _RISU, "找不到安裝好的 risu 指令，請先執行 uv sync"
        self._folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._out = Path(self._folder.name, "stdout")
        self._err = Path(self._folder.name, "stderr")
        options = {}
        if sys.platform == "win32":
            # 「忽略 Ctrl+C」會被子程序繼承，先在這裡關掉；子程序用自己的隱藏 console。
            ctypes.WinDLL("kernel32").SetConsoleCtrlHandler(None, False)
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            # 自成一個 session，Ctrl+C 與逾時才能整組送達。
            options["start_new_session"] = True
        with self._out.open("wb") as out, self._err.open("wb") as err:
            self.process = subprocess.Popen(
                [_RISU, *args],
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                env=_environment(env),
                **options,
            )

    def output(self) -> tuple[str, str]:
        """到目前為止的 stdout 與 stderr。"""
        return tuple(
            path.read_bytes().decode("utf-8", "replace") for path in (self._out, self._err)
        )

    def interrupt(self) -> None:
        """像使用者按下 Ctrl+C。"""
        if sys.platform == "win32":
            subprocess.run(
                [sys.executable, "-c", _SEND_CTRL_C, str(self.process.pid)],
                creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=30,
            )
        else:
            os.killpg(self.process.pid, signal.SIGINT)

    def wait(self, timeout: float = TIME_LIMIT_SECONDS) -> tuple[int, str, str]:
        try:
            code = self.process.wait(timeout)
        except subprocess.TimeoutExpired:
            self.kill()
            out, err = self.output()
            raise TimeoutError(
                f"risu 超過 {timeout} 秒沒有結束。\nstdout：\n{out}\nstderr：\n{err}"
            ) from None
        return code, *self.output()

    def kill(self) -> None:
        """結束整個程序樹。"""
        if self.process.poll() is not None:
            return
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(self.process.pid)], capture_output=True
            )
        else:
            os.killpg(self.process.pid, signal.SIGKILL)
        self.process.wait(10)


def start_risu(*args: str, env: dict[str, str] | None = None) -> Risu:
    return Risu(args, env)


def risu(*args: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    return start_risu(*args, env=env).wait()

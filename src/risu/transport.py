"""Transport：RISU 連到 Remote Host 執行腳本的方式，預設為 SSH。"""

import asyncio
import shlex
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from os import PathLike
from typing import Protocol

import asyncssh

# 不下載模型的指令一開始就丟掉 Remote Host 環境裡的 Hugging Face token。
DROP_HUB_TOKENS = "unset HF_TOKEN HUGGING_FACE_HUB_TOKEN"


@dataclass(frozen=True)
class CommandResult:
    exit_status: int
    stdout: str
    stderr: str


# 收到遠端輸出時呼叫：第一個參數是 "stdout" 或 "stderr"，第二個是剛收到的文字。
OutputCallback = Callable[[str, str], None]


class Transport(Protocol):
    def run_script(
        self,
        script: str,
        *,
        files: Mapping[str, str] | None = None,
        on_output: OutputCallback | None = None,
    ) -> CommandResult: ...


class TransportError(Exception):
    """無法經 Transport 完成腳本執行。"""


class ConnectError(TransportError):
    """連不上 Remote Host，或連線中斷。"""


class AuthError(TransportError):
    """Remote Host 不接受登入憑證。"""


class HostKeyError(TransportError):
    """Remote Host 的 host key 無法驗證。"""


class LocalSetupError(TransportError):
    """Operator 這一端的 SSH 設定無法使用，例如私鑰有密碼保護或設定檔有誤。"""


class UploadError(TransportError):
    """無法把腳本寫到 Remote Host。"""


class SshTransport:
    def __init__(
        self,
        host: str,
        port: int | None = None,
        username: str | None = None,
        identity: str | PathLike[str] | None = None,
        known_hosts: str | PathLike[str] | None = None,
    ) -> None:
        self._host = host
        # 只轉交呼叫端有給的選項，其餘沿用 asyncssh（含 ~/.ssh/config）的預設。
        # known_hosts 絕不能以 None 傳入：asyncssh 會因此停用 host key 驗證。
        self._options: dict[str, object] = {}
        if port is not None:
            self._options["port"] = port
        if username is not None:
            self._options["username"] = username
        if identity is not None:
            self._options["client_keys"] = [str(identity)]
        if known_hosts is not None:
            self._options["known_hosts"] = str(known_hosts)

    def run_script(
        self,
        script: str,
        *,
        files: Mapping[str, str] | None = None,
        on_output: OutputCallback | None = None,
    ) -> CommandResult:
        """把 script 經 stdin 交給 Remote Host 的 `bash -s` 執行。

        files 是「遠端絕對路徑 → 內容」，會在執行 script 之前寫到 Remote Host（權限 700）。
        on_output 讓呼叫端在腳本執行期間即時收到輸出。
        """
        return self._guard(self._run_script(script, files or {}, on_output))

    def forward_local_port(
        self, local_port: int, remote_port: int, on_ready: Callable[[int], None]
    ) -> None:
        """把本機 127.0.0.1:local_port 轉到 Remote Host 的 127.0.0.1:remote_port，直到被中斷。"""
        self._guard(self._forward(local_port, remote_port, on_ready))

    def _guard(self, coroutine):
        try:
            return asyncio.run(coroutine)
        except asyncssh.PermissionDenied as error:
            raise AuthError(str(error)) from error
        except asyncssh.HostKeyNotVerifiable as error:
            raise HostKeyError(str(error)) from error
        except TransportError:
            raise
        except (OSError, asyncssh.Error) as error:
            raise ConnectError(str(error) or type(error).__name__) from error
        except ValueError as error:
            # asyncssh 以 ValueError 的子類別回報讀不了的私鑰（例如有密碼保護）與設定檔錯誤。
            raise LocalSetupError(str(error) or type(error).__name__) from error

    def _require_host_key_verification(self) -> None:
        # ~/.ssh/config 的 UserKnownHostsFile none 會讓 asyncssh 不驗證 host key。
        # config=() 讓它和 asyncssh.connect 一樣讀 ~/.ssh/config；此類別的預設是不讀。
        options = asyncssh.SSHClientConnectionOptions(
            config=(), host=self._host, **self._options
        )
        if options.known_hosts is None:
            raise HostKeyError(
                "~/.ssh/config 設定了 UserKnownHostsFile none；RISU 不會在停用 host key 驗證的情況下連線"
            )

    def _connect(self):
        self._require_host_key_verification()
        # 不論 ~/.ssh/config 怎麼寫，都不把 agent 或 X11 轉給 Remote Host。
        return asyncssh.connect(
            self._host,
            connect_timeout=10,
            keepalive_interval=30,
            agent_forwarding=False,
            x11_forwarding=False,
            **self._options,
        )

    async def _run_script(
        self, script: str, files: Mapping[str, str], on_output: OutputCallback | None
    ) -> CommandResult:
        async with self._connect() as connection:
            for path, content in files.items():
                quoted = shlex.quote(path)
                # 目錄必須是 root 自己的真實目錄；先移除暫存檔名，避免順著預先放好的 symlink 寫出去。
                upload = (
                    f"{DROP_HUB_TOKENS} && umask 077 && d=\"$(dirname {quoted})\" && mkdir -p \"$d\" && "
                    f"[ ! -L \"$d\" ] && [ -O \"$d\" ] && chmod 700 \"$d\" && "
                    f"rm -f {quoted}.tmp && cat > {quoted}.tmp && "
                    f"chmod 700 {quoted}.tmp && mv -f {quoted}.tmp {quoted}"
                )
                uploaded = await connection.run(
                    upload, input=content, check=False, request_pty=False
                )
                if uploaded.returncode != 0:
                    detail = str(uploaded.stderr).strip() or f"exit {uploaded.returncode}"
                    raise UploadError(f"{path}：{detail}")
            async with connection.create_process(
                "bash -s", encoding="utf-8", errors="replace", request_pty=False
            ) as process:
                process.stdin.write(script)
                process.stdin.write_eof()
                collected: dict[str, list[str]] = {"stdout": [], "stderr": []}

                async def pump(reader, name: str) -> None:
                    # 有即時輸出的呼叫端自己處理內容；不再另外累積，長時間的部署才不會吃光記憶體。
                    while chunk := await reader.read(4096):
                        if on_output is not None:
                            on_output(name, chunk)
                        else:
                            collected[name].append(chunk)

                await asyncio.gather(
                    pump(process.stdout, "stdout"), pump(process.stderr, "stderr")
                )
                await process.wait()
                returncode = process.returncode
        if returncode is None:
            raise ConnectError("連線在腳本結束前中斷")
        return CommandResult(
            exit_status=returncode,
            stdout="".join(collected["stdout"]),
            stderr="".join(collected["stderr"]),
        )

    async def _forward(
        self, local_port: int, remote_port: int, on_ready: Callable[[int], None]
    ) -> None:
        async with self._connect() as connection:
            listener = await connection.forward_local_port(
                "127.0.0.1", local_port, "127.0.0.1", remote_port
            )
            on_ready(listener.get_port())
            await connection.wait_closed()

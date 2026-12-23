"""RISU 印出的 Remote Host 文字沒有控制字元，經 CLI 檢查。"""

import asyncio
import threading
import unicodedata
from types import SimpleNamespace

import asyncssh
import pytest

from probes import in_host
from risu_cli import risu, ssh_options


def _login_shell_runs(machine, commands: str) -> None:
    """寫進 /root/.bashrc：sshd 為每個指令開的 bash 都會先執行它。"""
    in_host(machine.container, "sh", "-c", "cat > /root/.bashrc", input=commands.encode())


def _assert_harmless(*outputs: str) -> None:
    """沒有控制字元與 Cf 類字元，也沒有跳脫序列的殘餘，包含寫成 \\x1b 的形式。"""
    for output in outputs:
        found = {char for char in output if char not in "\n\r\t" and unicodedata.category(char) in ("Cc", "Cf")}
        assert not found, repr(output)
        for rest in ("[31m", "[0m", "\\x1b"):
            assert rest not in output, repr(output)


def test_the_reason_of_a_failed_preflight_script_is_clean(fresh_host_b, client_key):
    _login_shell_runs(fresh_host_b, "printf '\\033[31m磁碟已滿\\033[0m\\n' >&2; exit 3\n")

    code, out, err = risu("preflight", *ssh_options(fresh_host_b, client_key))

    assert code == 2
    assert "Preflight 腳本以 3 結束" in err and "磁碟已滿" in err
    _assert_harmless(out, err)


def test_streamed_output_is_clean_when_a_sequence_arrives_in_pieces(fresh_host_b, client_key):
    # 一段序列分三次寫出；之後 stdout 停在一段沒有結束的序列上，stderr 的訊息仍要完整。
    _login_shell_runs(
        fresh_host_b,
        "printf '\\033['; sleep 0.3; printf '3'; sleep 0.3; printf '1mWELCOME\\n\\033]0;'; sleep 0.3\n",
    )

    code, out, err = risu("status", *ssh_options(fresh_host_b, client_key))

    assert code == 1
    assert out.splitlines() == ["WELCOME"]
    assert "尚未完成首次部署。請先執行 risu deploy。" in err
    _assert_harmless(out, err)


def _install(machine, name: str, printf_format: str) -> None:
    """在容器裡放一個只印出指定內容的指令。"""
    program = f"cat > /usr/local/bin/{name} && chmod 755 /usr/local/bin/{name}"
    in_host(machine.container, "sh", "-c", program, input=f"#!/bin/sh\nprintf '{printf_format}'\n".encode())


def test_a_check_detail_stays_on_one_clean_line(fresh_host_b, client_key):
    # GPU 名稱帶顏色、CR 與 U+202E；python3 的版本帶 tab 與第二行。
    _install(fresh_host_b, "nvidia-smi", r"Fake \033[31mRTX\033[0m 30\r90\342\200\256, 24576 MiB\n")
    _install(fresh_host_b, "python3", r"Python\t3.99\n(debug build)\n")

    code, out, err = risu("preflight", *ssh_options(fresh_host_b, client_key))

    assert code == 0, out + err
    assert "[通過] gpu（NVIDIA GPU）：Fake RTX 30 90, 24576 MiB" in out.splitlines()
    assert "[通過] python3（Python 3）：Python 3.99 (debug build)" in out.splitlines()
    _assert_harmless(out, err)


_SERVER_TEXT = "\x1b[31m伺服器\r\n維護中\x1b[0m"


class _Refusing(asyncssh.SSHServer):
    """登入時以 disconnect 給的原因碼斷線；沒有原因碼時不需認證就讓人登入。"""

    def __init__(self, disconnect: int | None) -> None:
        self._disconnect = disconnect

    def connection_made(self, connection) -> None:
        self._connection = connection

    def begin_auth(self, username: str) -> bool:
        if self._disconnect is not None:
            self._connection.disconnect(self._disconnect, _SERVER_TEXT)
        return False


async def _fail_every_command(process) -> None:
    await process.stdin.read()  # 先收完上傳的內容，指令才以失敗結束
    process.stderr.write(_SERVER_TEXT + "\n")
    process.exit(1)


@pytest.fixture
def ssh_server(tmp_path):
    """在測試程序裡開一個 SSH server，回傳 ssh_options() 需要的 port 與 known_hosts。"""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    host_key = asyncssh.generate_private_key("ssh-ed25519")
    servers = []

    async def listen(disconnect: int | None):
        return await asyncssh.listen(
            "127.0.0.1", 0, server_host_keys=[host_key],
            server_factory=lambda: _Refusing(disconnect), process_factory=_fail_every_command,
        )

    def start(disconnect: int | None = None):
        servers.append(asyncio.run_coroutine_threadsafe(listen(disconnect), loop).result(10))
        port = servers[-1].get_port()
        known_hosts = tmp_path / "known_hosts"
        public_key = host_key.export_public_key().decode()
        known_hosts.write_text(f"[127.0.0.1]:{port} {public_key}", encoding="utf-8")
        return SimpleNamespace(port=port, known_hosts=known_hosts)

    async def close():
        for server in servers:
            server.close()
            await server.wait_closed()
        await asyncio.sleep(0.1)  # 讓被取消的 accept 結束，event loop 停下時才沒有未完成的工作

    yield start

    asyncio.run_coroutine_threadsafe(close(), loop).result(10)
    loop.call_soon_threadsafe(loop.stop)
    thread.join(10)
    loop.close()


def _assert_on_one_line(err: str, label: str) -> None:
    """RISU 的說明與 server 的文字在同一行；文字裡的 CR 與換行各換成一個空白。"""
    (line,) = [line for line in err.splitlines() if "伺服器" in line]
    assert label in line and "伺服器  維護中" in line, err


@pytest.mark.parametrize(
    "disconnect, label",
    [
        pytest.param(asyncssh.DISC_BY_APPLICATION, "連線失敗", id="connection"),
        pytest.param(asyncssh.DISC_NO_MORE_AUTH_METHODS_AVAILABLE, "認證失敗", id="authentication"),
        pytest.param(asyncssh.DISC_HOST_KEY_NOT_VERIFIABLE, "host key 無法驗證", id="host key"),
    ],
)
def test_a_disconnect_shows_the_text_of_the_server_clean(ssh_server, client_key, disconnect, label):
    server = ssh_server(disconnect=disconnect)

    code, out, err = risu("preflight", *ssh_options(server, client_key))

    assert code == 2
    _assert_on_one_line(err, label)
    _assert_harmless(out, err)


def test_a_failed_upload_shows_the_text_of_the_server_clean(ssh_server, client_key):
    server = ssh_server()

    code, out, err = risu("status", *ssh_options(server, client_key))

    assert code == 2
    _assert_on_one_line(err, "無法把部署腳本寫到遠端主機")
    _assert_harmless(out, err)

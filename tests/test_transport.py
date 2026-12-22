"""SshTransport 對真正的 sshd（容器 A）。"""

import socket

import pytest

from risu.transport import AuthError, ConnectError, HostKeyError, SshTransport


def ssh_to(host, identity) -> SshTransport:
    return SshTransport(
        "127.0.0.1",
        port=host.port,
        username="root",
        identity=identity,
        known_hosts=host.known_hosts,
    )


def test_stdout_stderr_and_exit_status_are_returned_separately(host_a, client_key):
    transport = ssh_to(host_a, client_key)

    result = transport.run_script("echo out\necho err >&2\nexit 3\n")

    assert result.stdout == "out\n"
    assert result.stderr == "err\n"
    assert result.exit_status == 3


def test_unauthorized_key_is_an_auth_error(host_a, unauthorized_key):
    transport = ssh_to(host_a, unauthorized_key)

    with pytest.raises(AuthError):
        transport.run_script("true\n")


def closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_closed_port_is_a_connect_error(client_key):
    transport = SshTransport(
        "127.0.0.1", port=closed_port(), username="root", identity=client_key
    )

    with pytest.raises(ConnectError):
        transport.run_script("true\n")


def test_unknown_host_key_is_a_host_key_error(host_a, client_key, tmp_path):
    empty_known_hosts = tmp_path / "known_hosts"
    empty_known_hosts.write_text("", encoding="utf-8")
    transport = SshTransport(
        "127.0.0.1",
        port=host_a.port,
        username="root",
        identity=client_key,
        known_hosts=empty_known_hosts,
    )

    with pytest.raises(HostKeyError):
        transport.run_script("true\n")


def use_home(monkeypatch, home):
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    (home / ".ssh").mkdir()


def test_ssh_config_cannot_turn_off_host_key_verification(
    host_a, client_key, tmp_path, monkeypatch
):
    use_home(monkeypatch, tmp_path)
    (tmp_path / ".ssh" / "config").write_text(
        "Host *\n  UserKnownHostsFile none\n", encoding="utf-8"
    )
    transport = SshTransport(
        "127.0.0.1", port=host_a.port, username="root", identity=client_key
    )

    with pytest.raises(HostKeyError):
        transport.run_script("true\n")


def test_without_known_hosts_the_default_file_in_home_is_used(
    host_a, client_key, tmp_path, monkeypatch
):
    use_home(monkeypatch, tmp_path)
    (tmp_path / ".ssh" / "known_hosts").write_bytes(host_a.known_hosts.read_bytes())
    transport = SshTransport(
        "127.0.0.1", port=host_a.port, username="root", identity=client_key
    )

    assert transport.run_script("echo ok\n").stdout == "ok\n"


def test_connection_lost_while_the_script_runs_is_a_connect_error(host_a, client_key):
    transport = ssh_to(host_a, client_key)

    with pytest.raises(ConnectError):
        transport.run_script("kill -KILL $PPID\nsleep 5\n")

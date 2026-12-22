"""以 Docker 容器充當 Remote Host。Docker 無法使用時測試會失敗，不會略過。"""

import socket
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import asyncssh
import pytest

import deploy_host
import v010

_IMAGE = "risu-test-sshd"
_CONTEXT = Path(__file__).parent / "ssh_host"
_FAKE_NVIDIA_SMI = b"#!/bin/sh\necho 'Fake RTX 3090, 24576 MiB'\n"
_INSTALL_KEY = """
set -eu
key=$(cat)
for user in root student; do
    home=$(getent passwd "$user" | cut -d: -f6)
    install -d -m 700 -o "$user" -g "$user" "$home/.ssh"
    printf '%s\\n' "$key" > "$home/.ssh/authorized_keys"
    chown "$user:$user" "$home/.ssh/authorized_keys"
    chmod 600 "$home/.ssh/authorized_keys"
done
"""


def docker(*args: str, input: bytes | None = None) -> str:
    result = subprocess.run(["docker", *args], input=input, capture_output=True)
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", "replace")
        raise RuntimeError(f"docker {' '.join(args)} 失敗：{stderr}")
    return result.stdout.decode("utf-8")


@dataclass(frozen=True)
class SshHost:
    container: str
    port: int
    known_hosts: Path


def _new_key(path: Path) -> Path:
    key = asyncssh.generate_private_key("ssh-ed25519")
    key.write_private_key(str(path))
    key.write_public_key(f"{path}.pub")
    return path


def _wait_for_sshd(port: int) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as sock:
                if sock.recv(4) == b"SSH-":
                    return
        except OSError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"sshd 在 port {port} 沒有回應")


@pytest.fixture(scope="session")
def ssh_image() -> str:
    docker("build", "-t", _IMAGE, str(_CONTEXT))
    return _IMAGE


@pytest.fixture(scope="session")
def client_key(tmp_path_factory) -> Path:
    return _new_key(tmp_path_factory.mktemp("keys") / "client")


@pytest.fixture(scope="session")
def unauthorized_key(tmp_path_factory) -> Path:
    return _new_key(tmp_path_factory.mktemp("keys") / "unauthorized")


def _start_container(
    name: str, image: str, client_key: Path, *docker_options: str, command: tuple[str, ...] = ()
) -> None:
    docker("run", "-d", "--name", name, "-p", "127.0.0.1::22", *docker_options, image, *command)
    public_key = Path(f"{client_key}.pub").read_bytes()
    docker("exec", "-i", name, "bash", "-c", _INSTALL_KEY, input=public_key)


def _ssh_host(name: str, folder: Path) -> SshHost:
    port = int(docker("port", name, "22/tcp").splitlines()[0].rsplit(":", 1)[1])
    host_key = docker("exec", name, "cat", "/etc/ssh/ssh_host_ed25519_key.pub").split()
    known_hosts = folder / "known_hosts"
    known_hosts.write_text(f"[127.0.0.1]:{port} {host_key[0]} {host_key[1]}\n", encoding="utf-8")
    _wait_for_sshd(port)
    return SshHost(container=name, port=port, known_hosts=known_hosts)


def _add_gpu_stand_ins(name: str) -> None:
    """假 nvidia-smi、沒有任何參數說明的 llama-server，以及空的 /models。"""
    install = "cat > /usr/local/bin/nvidia-smi && chmod 755 /usr/local/bin/nvidia-smi"
    docker("exec", "-i", name, "sh", "-c", install, input=_FAKE_NVIDIA_SMI)
    install = "cat > /usr/local/bin/llama-server && chmod 755 /usr/local/bin/llama-server"
    docker("exec", "-i", name, "sh", "-c", install, input=b"#!/bin/sh\nexit 0\n")
    docker("exec", name, "mkdir", "-p", "/models")


def _remove(names: list[str]) -> None:
    for name in names:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


@pytest.fixture(scope="session")
def start_ssh_host(ssh_image, client_key, tmp_path_factory):
    started = []

    def start(role: str, *, gpu: bool = False) -> SshHost:
        name = f"risu-test-{role}-{uuid.uuid4().hex[:8]}"
        started.append(name)
        _start_container(name, ssh_image, client_key)
        if gpu:
            _add_gpu_stand_ins(name)
        return _ssh_host(name, tmp_path_factory.mktemp(role))

    yield start

    _remove(started)


@pytest.fixture(scope="session")
def host_a(start_ssh_host) -> SshHost:
    """沒有 GPU 的 Remote Host。"""
    return start_ssh_host("a")


@pytest.fixture(scope="session")
def host_b(start_ssh_host) -> SshHost:
    """裝了假 nvidia-smi 與假 llama-server 的 Remote Host。"""
    return start_ssh_host("b", gpu=True)


@pytest.fixture
def fresh_host_b(ssh_image, client_key, tmp_path_factory):
    """條件與 host_b 相同、只給一個測試用的主機；會在主機上留下檔案的測試用它。"""
    name = f"risu-test-b-{uuid.uuid4().hex[:8]}"
    try:
        _start_container(name, ssh_image, client_key)
        _add_gpu_stand_ins(name)
        yield _ssh_host(name, tmp_path_factory.mktemp("b"))
    finally:
        _remove([name])


@pytest.fixture(scope="session")
def downloads(pytestconfig) -> dict[str, bytes]:
    return deploy_host.fetch_downloads(pytestconfig.cache.mkdir("risu-downloads"))


@pytest.fixture(scope="session")
def deploy_files(downloads) -> bytes:
    return deploy_host.build_files(downloads, _FAKE_NVIDIA_SMI)


@pytest.fixture
def new_host(ssh_image, client_key, deploy_files, tmp_path_factory):
    """每呼叫一次開一個部署用容器，測試結束時移除（失敗也一樣）。

    容器解析不到公開的網域名稱。docker_options 是額外的 docker run 選項；command 取代
    image 的啟動指令（要自己啟動 sshd）；environment 會寫進 /etc/environment，之後的每個 SSH session 都讀得到。
    """
    started: list[str] = []

    def new(
        *docker_options: str, environment: dict[str, str] | None = None, command: tuple[str, ...] = ()
    ) -> SshHost:
        name = f"risu-test-deploy-{uuid.uuid4().hex[:8]}"
        started.append(name)
        options = ("--dns", "127.0.0.1", *docker_options)
        _start_container(name, ssh_image, client_key, *options, command=command)
        docker("exec", "-i", name, "sh", "-c", deploy_host.UNPACK, input=deploy_files)
        docker("exec", "-d", name, "python3", "/opt/risu-test/hub.py")
        ready = f"until curl -s -o /dev/null {deploy_host.HUB_ENDPOINT}; do sleep 0.1; done"
        docker("exec", name, "timeout", "20", "sh", "-c", ready)
        variables = {"HF_ENDPOINT": deploy_host.HUB_ENDPOINT, **(environment or {})}
        lines = "".join(f"{key}={value}\n" for key, value in variables.items())
        docker("exec", "-i", name, "sh", "-c", "cat >> /etc/environment", input=lines.encode())
        return _ssh_host(name, tmp_path_factory.mktemp("deploy"))

    yield new

    _remove(started)


@pytest.fixture
def v010_deployment(client_key):
    """在 new_host() 的主機上建立 v0.1.0 的 Deployment；settings 是另外加上或取代的環境變數。"""

    def create(machine: SshHost, engine: str, settings: dict[str, str] | None = None) -> None:
        v010.deploy(machine, client_key, engine, settings)

    return create

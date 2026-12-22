"""以 Docker 容器充當 Remote Host。Docker 無法使用時測試會失敗，不會略過。"""

import socket
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import asyncssh
import pytest

_IMAGE = "risu-test-sshd"
_CONTEXT = Path(__file__).parent / "ssh_host"
_FAKE_NVIDIA_SMI = b"#!/bin/sh\necho 'Fake RTX 3090, 24576 MiB'\n"
# 假的 Basalt：只實作部署腳本會用到的介面（doctor、serve、/health、/v1/*、API Key）。
# Gateway（Caddy）與 uv 是部署腳本下載的真品。
_FAKE_BASALT_PYPROJECT = b'[project]\nname = "fake-basalt"\nversion = "0"\nrequires-python = ">=3.10"\n'
_FAKE_BASALT = b'''#!/usr/bin/env python3
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

if sys.argv[1] in ("doctor", "--version"):
    print("fake basalt: ok")
    sys.exit(0)
args = sys.argv[2:]
config = json.load(open(args[args.index("--config") + 1]))
key = open(args[args.index("--api-key-file") + 1]).readline().strip()
alias = config["models"][0]["alias"]


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        return self.headers.get("Authorization") == "Bearer " + key

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, {"status": "ok", "loaded": True})
        elif not self.authorized():
            self.reply(401, {"error": "unauthorized"})
        elif self.path == "/v1/models":
            self.reply(200, {"data": [{"id": alias}]})
        else:
            self.reply(404, {})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not self.authorized():
            self.reply(401, {"error": "unauthorized"})
        elif self.path == "/v1/chat/completions":
            self.reply(200, {"model": alias, "choices": [{"message": {"content": "ready"}}]})
        else:
            self.reply(404, {})

    def log_message(self, *a):
        pass


server = config["server"]
HTTPServer((server["host"], server["port"]), Handler).serve_forever()
'''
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


@pytest.fixture(scope="session")
def start_ssh_host(ssh_image, client_key, tmp_path_factory):
    started = []

    def start(role: str, *, gpu: bool = False) -> SshHost:
        name = f"risu-test-{role}-{uuid.uuid4().hex[:8]}"
        started.append(name)
        docker("run", "-d", "--name", name, "-p", "127.0.0.1::22", ssh_image)
        public_key = Path(f"{client_key}.pub").read_bytes()
        docker("exec", "-i", name, "bash", "-c", _INSTALL_KEY, input=public_key)
        if gpu:
            install = "cat > /usr/local/bin/nvidia-smi && chmod 755 /usr/local/bin/nvidia-smi"
            docker("exec", "-i", name, "sh", "-c", install, input=_FAKE_NVIDIA_SMI)
            install = "cat > /usr/local/bin/llama-server && chmod 755 /usr/local/bin/llama-server"
            docker("exec", "-i", name, "sh", "-c", install, input=b"#!/bin/sh\nexit 0\n")
            docker("exec", name, "mkdir", "-p", "/opt/basalt/bin", "/models")
            install = "cat > /opt/basalt/bin/basalt && chmod 755 /opt/basalt/bin/basalt"
            docker("exec", "-i", name, "sh", "-c", install, input=_FAKE_BASALT)
            install = "cat > /opt/basalt/pyproject.toml"
            docker("exec", "-i", name, "sh", "-c", install, input=_FAKE_BASALT_PYPROJECT)
            docker("exec", name, "sh", "-c", ": > /models/fake.basalt")
            # 讓部署腳本認為主機已有 CUDA 13 的 cuBLAS，測試才不會去下載 600 MB 的函式庫。
            cublas = "mkdir -p /usr/local/cuda-13.0/lib64 && cd /usr/local/cuda-13.0/lib64 && : > libcublas.so.13 && : > libcublasLt.so.13"
            docker("exec", name, "sh", "-c", cublas)
        port = int(docker("port", name, "22/tcp").splitlines()[0].rsplit(":", 1)[1])
        host_key = docker("exec", name, "cat", "/etc/ssh/ssh_host_ed25519_key.pub").split()
        known_hosts = tmp_path_factory.mktemp(role) / "known_hosts"
        known_hosts.write_text(
            f"[127.0.0.1]:{port} {host_key[0]} {host_key[1]}\n", encoding="utf-8"
        )
        _wait_for_sshd(port)
        return SshHost(container=name, port=port, known_hosts=known_hosts)

    yield start

    for name in started:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


@pytest.fixture(scope="session")
def host_a(start_ssh_host) -> SshHost:
    """沒有 GPU 的 Remote Host。"""
    return start_ssh_host("a")


@pytest.fixture(scope="session")
def host_b(start_ssh_host) -> SshHost:
    """裝了假 nvidia-smi 與假 llama-server 的 Remote Host。"""
    return start_ssh_host("b", gpu=True)

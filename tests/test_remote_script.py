"""在容器內直接執行隨套件發行的 Preflight 腳本，檢查原始的 line protocol。"""

import subprocess
from importlib.resources import files

# v0.1.0 只接受 x86_64；測試容器跑在 x86_64 的 Docker 上。
_ARCH_PASS = ("check\tarch\tpass\tx86_64",)


def run_bundled_script(container: str, *exec_options: str):
    script = files("risu").joinpath("remote/preflight.sh").read_bytes()
    return subprocess.run(
        ["docker", "exec", "-i", *exec_options, container, "bash", "-s"],
        input=script,
        capture_output=True,
    )


def test_root_on_a_host_without_gpu_fails_only_the_gpu_check(host_a):
    result = run_bundled_script(host_a.container)

    header, os_line, arch_line, root_line, gpu_line, python_line, llama_line, *engine_lines = (
        result.stdout.decode().splitlines()
    )
    assert result.returncode == 0
    assert header == "RISU-PREFLIGHT 1"
    assert os_line == "check\tos\tpass\tLinux"
    assert arch_line in _ARCH_PASS
    assert root_line == "check\troot\tpass\tuid=0"
    assert gpu_line == "check\tgpu\tfail\tnvidia-smi not found"
    assert python_line.startswith("check\tpython3\tpass\tPython 3.")
    assert llama_line == "check\tllama-server\tfail\tllama-server not found"
    assert [line.split("\t")[1:3] for line in engine_lines] == [
        ["vllm", "fail"],
        ["curl", "pass"],
        ["glibc", "pass"],
    ]


def test_root_on_a_host_with_a_gpu_passes_every_check(host_b):
    result = run_bundled_script(host_b.container)

    header, os_line, arch_line, root_line, gpu_line, python_line, llama_line, *engine_lines = (
        result.stdout.decode().splitlines()
    )
    assert result.returncode == 0
    assert header == "RISU-PREFLIGHT 1"
    assert os_line == "check\tos\tpass\tLinux"
    assert arch_line in _ARCH_PASS
    assert root_line == "check\troot\tpass\tuid=0"
    assert gpu_line == "check\tgpu\tpass\tFake RTX 3090, 24576 MiB"
    assert python_line.startswith("check\tpython3\tpass\tPython 3.")
    assert llama_line == "check\tllama-server\tpass\t/usr/local/bin/llama-server"


def test_non_root_user_fails_the_root_check(host_a):
    result = run_bundled_script(host_a.container, "-u", "student")

    header, os_line, arch_line, root_line, gpu_line, python_line, llama_line, *engine_lines = (
        result.stdout.decode().splitlines()
    )
    assert result.returncode == 0
    assert header == "RISU-PREFLIGHT 1"
    assert root_line == "check\troot\tfail\tuid=1001"

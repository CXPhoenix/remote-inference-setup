"""run_preflight 經真正的 SSH 執行隨套件發行的腳本。"""

from risu.preflight import run_preflight
from risu.transport import SshTransport


def preflight_over_ssh(host, identity):
    transport = SshTransport(
        "127.0.0.1",
        port=host.port,
        username="root",
        identity=identity,
        known_hosts=host.known_hosts,
    )
    return run_preflight(transport)


def test_host_without_gpu_fails_only_the_gpu_check(host_a, client_key):
    report = preflight_over_ssh(host_a, client_key)

    assert report.passed is False
    assert [(check.id, check.passed) for check in report.checks] == [
        ("os", True),
        ("arch", True),
        ("root", True),
        ("gpu", False),
        ("python3", True),
        ("llama-server", False),
        ("vllm", False),
        ("curl", True),
        ("glibc", True),
    ]


def test_host_with_gpu_and_llama_server_reports_each_engine_requirement(host_b, client_key):
    report = preflight_over_ssh(host_b, client_key)

    passed = {check.id: check.passed for check in report.checks}
    assert passed == {
        "os": True,
        "arch": True,
        "root": True,
        "gpu": True,
        "python3": True,
        "llama-server": True,
        "vllm": False,
        "curl": True,
        "glibc": True,
    }

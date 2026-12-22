"""部署腳本的時間限制：以環境變數傳入，`limits` 動作印出依環境變數與預設值算出的值。CLI 不提供這個動作。"""

import subprocess
from importlib.resources import files

import pytest

from risu_cli import risu

# 規格的預設值（秒）；vLLM worker 的 20 秒不在規格內，沿用現值，T-0008 會改。
_DEFAULTS = {
    "deploy_student_llama.sh": {
        "RISU_LOAD_LIMIT_SECONDS": "900",
        "RISU_REPLY_LIMIT_SECONDS": "300",
        "RISU_ENGINE_GRACE_SECONDS": "45",
        "RISU_GATEWAY_GRACE_SECONDS": "45",
        "RISU_VLLM_WORKER_GRACE_SECONDS": "20",
    },
    "deploy_basalt.sh": {
        "RISU_LOAD_LIMIT_SECONDS": "1800",
        "RISU_REPLY_LIMIT_SECONDS": "300",
        "RISU_ENGINE_GRACE_SECONDS": "60",
        "RISU_GATEWAY_GRACE_SECONDS": "45",
    },
}


def _limits(container: str, script: str, variables: dict[str, str] | None = None) -> dict[str, str]:
    options = [word for name, value in (variables or {}).items() for word in ("-e", f"{name}={value}")]
    source = files("risu").joinpath("remote", script).read_bytes().replace(b"\r\n", b"\n")
    run = subprocess.run(
        ["docker", "exec", "-i", *options, container, "bash", "-s", "limits"],
        input=source, capture_output=True, timeout=60,
    )
    assert run.returncode == 0, run.stderr.decode("utf-8", "replace")
    return dict(line.split("=", 1) for line in run.stdout.decode().splitlines())


def _changes(container: str) -> set[str]:
    run = subprocess.run(["docker", "diff", container], capture_output=True, check=True, timeout=60)
    return set(run.stdout.decode().splitlines())


@pytest.mark.parametrize("script", list(_DEFAULTS))
def test_limits_reports_the_default_values_and_leaves_no_file(host_a, script):
    before = _changes(host_a.container)

    assert _limits(host_a.container, script) == _DEFAULTS[script]

    # bash 的 here-document 可能動到 /tmp 的時間，但不留下檔案。
    assert _changes(host_a.container) - before <= {"C /tmp"}


@pytest.mark.parametrize("script", list(_DEFAULTS))
def test_limits_takes_every_usable_value_from_the_environment(host_a, script):
    # 每個名稱給不同的值，名稱對調也會發現；最大值是 6 位數。
    given = {name: str(number) for number, name in enumerate(_DEFAULTS[script], start=7)}
    given["RISU_LOAD_LIMIT_SECONDS"] = "999999"

    assert _limits(host_a.container, script, given) == given


# 只接受 1 到 999999 的整數寫法。
@pytest.mark.parametrize("value", ["", "0", "-5", "08", "12x", "1 2", "1000000"])
@pytest.mark.parametrize("script", list(_DEFAULTS))
def test_limits_uses_the_default_for_an_unusable_value(host_a, script, value):
    given = {name: value for name in _DEFAULTS[script]}

    assert _limits(host_a.container, script, given) == _DEFAULTS[script]


def test_the_cli_does_not_offer_limits():
    code, _, err = risu("limits", "root@127.0.0.1")

    assert code == 2 and "invalid choice: 'limits'" in err, err

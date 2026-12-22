"""以子行程執行安裝後的 risu，對真正的 sshd 容器驗證輸出與 exit code。"""

import os
import subprocess


def risu(*args: str, env: dict[str, str] | None = None):
    result = subprocess.run(
        ["uv", "run", "risu", *args],
        capture_output=True,
        env={**os.environ, "PYTHONUTF8": "1", **(env or {})},
    )
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def target(host, client_key) -> list[str]:
    return [
        "root@127.0.0.1",
        "--port",
        str(host.port),
        "--identity",
        str(client_key),
        "--known-hosts",
        str(host.known_hosts),
    ]


def test_preflight_passes_on_a_host_that_meets_every_condition(host_b, client_key):
    code, out, _ = risu("preflight", *target(host_b, client_key))

    assert code == 0
    checks = [line for line in out.splitlines() if line.startswith("[")]
    assert len(checks) == 6
    assert all(line.startswith("[通過]") for line in checks)


def test_preflight_names_the_failed_checks_and_exits_1(host_a, client_key):
    code, out, _ = risu("preflight", *target(host_a, client_key))

    assert code == 1
    failed = [line.split("（")[0] for line in out.splitlines() if line.startswith("[未通過]")]
    assert failed == ["[未通過] gpu", "[未通過] llama-server"]


def test_preflight_leaves_no_file_on_the_remote_host(host_a, client_key):
    watched = ("/root", "/home", "/tmp", "/opt", "/usr", "/etc", "/workspace")

    def changed() -> set[str]:
        diff = subprocess.run(
            ["docker", "diff", host_a.container], capture_output=True, check=True
        ).stdout.decode()
        return {line for line in diff.splitlines() if line[2:].startswith(watched)}

    before = changed()
    risu("preflight", *target(host_a, client_key))

    assert changed() == before


def test_unreachable_host_exits_2_and_says_it_is_a_connection_problem(client_key, tmp_path):
    known_hosts = tmp_path / "known_hosts"
    known_hosts.write_text("", encoding="utf-8")

    code, _, err = risu(
        "preflight", "root@127.0.0.1", "--port", "1", "--identity", str(client_key),
        "--known-hosts", str(known_hosts),
    )

    assert code == 2
    assert "連線失敗" in err


def test_missing_host_argument_exits_2():
    code, _, _ = risu("preflight")

    assert code == 2


def test_status_before_any_deployment_reports_it_and_exits_1(host_a, client_key):
    code, out, err = risu("status", *target(host_a, client_key))

    assert code == 1
    assert "尚未完成首次部署" in out + err


def test_deploy_passes_the_model_path_to_the_remote_script(host_b, client_key):
    code, out, err = risu(
        "deploy", *target(host_b, client_key), "--model-path", "/models/missing.gguf"
    )

    # 假的 llama-server 沒有任何參數說明，部署腳本在檢查它時停下：
    # 這證明腳本已上傳、設定已送達，而且它的失敗會成為 exit 1。
    assert code == 1
    assert "llama.cpp 缺少參數" in out + err
    assert "deploy 沒有完成" in err


def test_deploy_rejects_both_model_sources_before_connecting(client_key):
    code, _, err = risu(
        "deploy", "root@127.0.0.1", "--port", "1", "--model-path", "/m.gguf",
        "--repo", "owner/repo", "--file", "m.gguf",
    )

    assert code == 2
    assert "只能擇一" in err


def test_key_before_any_deployment_exits_1(host_a, client_key):
    code, out, err = risu("key", *target(host_a, client_key))

    assert code == 1
    assert out == ""
    assert "尚未完成首次部署" in err


def test_preflight_for_basalt_checks_its_own_requirements(host_b, client_key):
    code, out, _ = risu("preflight", *target(host_b, client_key), "--engine", "basalt")

    assert code == 0
    checked = [line.split("（")[0] for line in out.splitlines() if line.startswith("[")]
    assert checked == [
        "[通過] os",
        "[通過] arch",
        "[通過] root",
        "[通過] gpu",
        "[通過] curl",
        "[通過] python3",
    ]


def test_switch_without_a_model_is_rejected_before_connecting():
    code, _, err = risu("switch", "root@127.0.0.1", "--port", "1")

    assert code == 2
    assert "switch 需要" in err


def test_vllm_does_not_accept_a_file_name():
    code, _, err = risu(
        "deploy", "root@127.0.0.1", "--port", "1", "--engine", "vllm",
        "--repo", "owner/repo", "--file", "x.safetensors",
    )

    assert code == 2
    assert "不接受 --file" in err


def test_vllm_deploy_reaches_the_script_which_reports_vllm_missing(host_b, client_key):
    code, out, err = risu(
        "deploy", *target(host_b, client_key), "--engine", "vllm", "--model-path", "/models"
    )

    assert code == 1
    assert "vllm" in (out + err).lower()


def test_bundled_reference_script_matches_its_recorded_hash():
    import hashlib
    import re
    from importlib.resources import files

    remote = files("risu").joinpath("remote")
    recorded = re.search(r"`([0-9a-f]{64})`", remote.joinpath("SOURCES.md").read_text("utf-8"))
    script = remote.joinpath("deploy_student_llama.sh").read_bytes().replace(b"\r\n", b"\n")

    assert hashlib.sha256(script).hexdigest() == recorded.group(1)

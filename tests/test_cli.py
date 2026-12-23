"""以子程序執行安裝後的 risu，對真正的 sshd 容器驗證輸出與 exit code。"""

import hashlib
import subprocess
from importlib.resources import files

from risu_cli import risu, ssh_options


def test_preflight_passes_on_a_host_that_meets_every_condition(host_b, client_key):
    code, out, _ = risu("preflight", *ssh_options(host_b, client_key))

    assert code == 0
    checks = [line for line in out.splitlines() if line.startswith("[")]
    assert len(checks) == 6
    assert all(line.startswith("[通過]") for line in checks)


def test_preflight_names_the_failed_checks_and_exits_1(host_a, client_key):
    code, out, _ = risu("preflight", *ssh_options(host_a, client_key))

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

    # 第一次 SSH 登入時系統自己會寫檔，先用不寫檔的 key 登入一次。
    risu("key", *ssh_options(host_a, client_key))
    before = changed()
    risu("preflight", *ssh_options(host_a, client_key))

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
    code, out, err = risu("status", *ssh_options(host_a, client_key))

    assert code == 1
    assert "尚未完成首次部署" in out + err


def test_deploy_passes_the_model_path_to_the_remote_script(fresh_host_b, client_key):
    code, out, err = risu(
        "deploy", *ssh_options(fresh_host_b, client_key), "--model-path", "/models/missing.gguf"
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
    code, out, err = risu("key", *ssh_options(host_a, client_key))

    assert code == 1
    assert out == ""
    assert "尚未完成首次部署" in err


def test_preflight_for_basalt_checks_its_own_requirements(host_b, client_key):
    code, out, _ = risu("preflight", *ssh_options(host_b, client_key), "--engine", "basalt")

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


def test_an_api_key_given_as_the_model_name_is_rejected_before_connecting():
    key = "sk-risu-" + "0123456789abcdef" * 4

    code, out, err = risu(
        "switch", "root@127.0.0.1", "--port", "1", "--model-path", "/models/m.gguf", "--name", f" {key} "
    )

    assert code == 2
    assert "--name" in err and "連線失敗" not in err, err
    assert key not in out + err


def test_vllm_does_not_accept_a_file_name():
    code, _, err = risu(
        "deploy", "root@127.0.0.1", "--port", "1", "--engine", "vllm",
        "--repo", "owner/repo", "--file", "x.safetensors",
    )

    assert code == 2
    assert "不接受 --file" in err


def test_vllm_deploy_reaches_the_script_which_reports_vllm_missing(fresh_host_b, client_key):
    code, out, err = risu(
        "deploy", *ssh_options(fresh_host_b, client_key), "--engine", "vllm", "--model-path", "/models"
    )

    assert code == 1
    assert "vllm" in (out + err).lower()


# 第三方腳本取得當下的雜湊（LF 行尾）。寫死在這裡，紀錄的兩欄一起改也會被發現。
_AS_OBTAINED = {
    "deploy_student_llama.sh": "49ca519a9c352864a355ecce8a0a9c9db39f2d5848f0090d2f3b1a0d383684fd",
    "prepare_linux_server.sh": "6fb8820e382949316f2b0fde9d549d8c7f5244ea56c49a5c170ed6809a6c98b8",
}


def _record_rows() -> list[list[str]]:
    """SOURCES.md 的表格列：檔名、來源與其他欄位。"""
    record = files("risu").joinpath("remote", "SOURCES.md").read_text("utf-8")
    return [
        [cell.strip().strip("`") for cell in line.split("|")[1:-1]]
        for line in record.splitlines()
        if line.startswith("| `")
    ]


def test_the_record_lists_exactly_the_shipped_remote_scripts():
    shipped = {path.name for path in files("risu").joinpath("remote").iterdir() if path.name.endswith(".sh")}

    assert {name for name, *_ in _record_rows()} == shipped


def test_every_third_party_script_is_recorded_as_obtained_and_as_shipped():
    remote = files("risu").joinpath("remote")
    rows = _record_rows()
    # 來源是網址的那幾列就是第三方腳本。
    third_party = {name: hashes for name, source, _, *hashes in rows if "://" in source}

    assert set(third_party) == set(_AS_OBTAINED)
    for name, hashes in third_party.items():
        shipped = remote.joinpath(name).read_bytes().replace(b"\r\n", b"\n")
        assert hashes == [_AS_OBTAINED[name], hashlib.sha256(shipped).hexdigest()], name

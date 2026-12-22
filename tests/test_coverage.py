"""專案的 coverage 指令：risu 子程序裡執行過的程式碼也要算進去。"""

import json
import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).parents[1]
# 不需要容器的 CLI 測試：它們只透過子程序執行 risu。
_CLI_TESTS = (
    "tests/test_cli.py::test_missing_host_argument_exits_2",
    "tests/test_cli.py::test_switch_without_a_model_is_rejected_before_connecting",
    "tests/test_cli.py::test_vllm_does_not_accept_a_file_name",
)


def test_coverage_counts_lines_run_in_risu_child_processes(tmp_path):
    report = tmp_path / "coverage.json"
    # 外層的 coverage 設定不帶進去，巢狀執行的資料只寫在自己的檔案。
    env = {k: v for k, v in os.environ.items() if not k.startswith("COVERAGE_PROCESS")}
    env["COVERAGE_FILE"] = str(tmp_path / ".coverage")

    run = subprocess.run(
        [
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "--cov=risu", f"--cov-report=json:{report}", *_CLI_TESTS,
        ],
        cwd=_ROOT, env=env, capture_output=True, timeout=300,
    )

    output = run.stdout.decode("utf-8", "replace")
    assert run.returncode == 0, output
    assert report.is_file(), f"沒有收集到任何 coverage 資料：{output[-600:]}"
    # 巢狀執行的資料在自己的檔案，不在外層的資料裡。
    assert (tmp_path / ".coverage").is_file()
    files = json.loads(report.read_text("utf-8"))["files"]
    functions = {Path(name).name: data["functions"] for name, data in files.items()}
    # 只匯入模組不會執行函式內的行。
    assert functions["cli.py"]["main"]["summary"]["covered_lines"] > 0
    assert functions["deploy.py"]["model_settings"]["summary"]["covered_lines"] > 0

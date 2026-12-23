"""Preflight：唯讀檢查 Remote Host 是否符合 Deployment 的條件。"""

from dataclasses import dataclass
from importlib import resources

from risu.terminal import clean_value

_HEADER = "RISU-PREFLIGHT 1"


class ProtocolError(Exception):
    """遠端腳本的輸出不符合約定的 line protocol。"""


@dataclass(frozen=True)
class Check:
    id: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class PreflightReport:
    checks: tuple[Check, ...]

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)


def parse_report(stdout: str) -> PreflightReport:
    lines = stdout.splitlines()
    if _HEADER not in lines:
        raise ProtocolError("輸出中找不到 header")
    checks = []
    for line in lines[lines.index(_HEADER) + 1 :]:
        if not line.startswith("check\t"):
            continue
        fields = line.split("\t")
        if len(fields) != 4:
            raise ProtocolError(f"檢查結果的欄位數錯誤：{clean_value(line)}")
        _, check_id, status, detail = fields
        if status not in ("pass", "fail"):
            raise ProtocolError(f"未知的檢查狀態：{clean_value(status)}")
        checks.append(Check(id=check_id, passed=status == "pass", detail=detail))
    if not checks:
        raise ProtocolError("輸出中沒有任何檢查結果")
    return PreflightReport(checks=tuple(checks))


# 放在每一段送往 Remote Host 的腳本最前面。
ENV_PRELUDE = r"""
# 主機可能讓每個 Bash 都印出執行的指令，或匯出所有變數；先關掉，之後的 token 與設定才不會跟著出去。
set +axv
# token 只給模型下載步驟：主機環境裡的先收起來，要從 Hugging Face 下載模型時才再匯出。
export -n HF_TOKEN HUGGING_FACE_HUB_TOKEN
# 經 SSH 進來的 shell 沒有容器啟動時設定的環境變數（PATH、LD_LIBRARY_PATH、CUDA 相關）。
# 從 PID 1 補回這幾類，llama-server、vllm 才找得到它們的共享程式庫。
if [[ -r /proc/1/environ ]]; then
    while IFS= read -r -d '' risu_entry; do
        risu_name=${risu_entry%%=*}; risu_value=${risu_entry#*=}
        case "$risu_name" in
            PATH) [[ ":$PATH:" == *":$risu_value:"* ]] || PATH="$PATH:$risu_value" ;;
            LD_LIBRARY_PATH|CUDA_*|NVIDIA_*|VIRTUAL_ENV)
                [[ -n "${!risu_name:-}" ]] || export "$risu_name=$risu_value" ;;
        esac
    done < /proc/1/environ
    export PATH
fi
unset risu_entry risu_name risu_value
# risu prepare 建置的 llama.cpp 把位置記在這個檔案裡。
for risu_env in /workspace/llama-cpp-env.sh /workspace/risu-vllm-env.sh; do
    if [[ -r $risu_env ]]; then
        # shellcheck disable=SC1090
        source "$risu_env"
    fi
done
unset risu_env
"""


def run_preflight(transport) -> PreflightReport:
    """在 Remote Host 上執行隨套件發行的 Preflight 腳本並解析結果。"""
    result = transport.run_script(ENV_PRELUDE + remote_script("preflight.sh"))
    if result.exit_status != 0:
        raise ProtocolError(f"Preflight 腳本以 {result.exit_status} 結束：{result.stderr.strip()}")
    return parse_report(result.stdout)


def remote_script(name: str) -> str:
    """讀出隨套件發行、要在 Remote Host 上執行的腳本，行尾一律為 LF。"""
    text = resources.files("risu").joinpath("remote", name).read_text(encoding="utf-8")
    return text.replace("\r\n", "\n")

"""Deployment 的操作：把隨套件發行的部署腳本送到 Remote Host 執行。"""

import re
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, replace

from risu.preflight import ENV_PRELUDE, ProtocolError, remote_script
from risu.transport import DROP_HUB_TOKENS, CommandResult, OutputCallback, Transport

ENGINES = ("llama.cpp", "vllm", "basalt")
ACTIONS = ("deploy", "switch", "status", "verify", "restart", "stop")


@dataclass(frozen=True)
class _Stack:
    """一種部署方式：隨套件發行的腳本、它在 Remote Host 上的位置與它保存狀態的地方。"""

    script: str
    remote_script: str
    state_file: str
    key_file: str


# llama.cpp 與 vLLM 共用參考網站的腳本；Basalt 用 RISU 自己的腳本。三者的 Gateway 都是 Caddy。
_CLASSIC = _Stack(
    script="deploy_student_llama.sh",
    remote_script="/workspace/risu/deploy_student_llama.sh",
    state_file="/workspace/student-llm/config.json",
    key_file="/workspace/student-llm/secrets/api-key.txt",
)
_BASALT = _Stack(
    script="deploy_basalt.sh",
    remote_script="/workspace/risu/deploy_basalt.sh",
    state_file="/workspace/basalt-llm/risu.env",
    key_file="/workspace/basalt-llm/secrets/api-key.txt",
)


def _stack(engine: str) -> _Stack:
    if engine not in ENGINES:
        raise ValueError(f"不支援的推論引擎：{engine}")
    return _BASALT if engine == "basalt" else _CLASSIC


def model_settings(
    *,
    engine: str = "llama.cpp",
    model_path: str | None = None,
    repo: str | None = None,
    file: str | None = None,
    revision: str | None = None,
    name: str | None = None,
    context: int | None = None,
    parallel: int | None = None,
    hf_token: str | None = None,
) -> dict[str, str]:
    """把 Operator 的模型選項轉成部署腳本讀取的環境變數。

    兩種來源擇一：Remote Host 上已下載的模型（model_path），或 Hugging Face 上的 repo。
    llama.cpp 用單檔 GGUF，Basalt 用單檔 .basalt，兩者從 Hugging Face 下載時要給檔名；
    vLLM 用整個 Transformers 模型目錄，不給檔名。兩種來源都沒給時不含模型設定，
    腳本會沿用 Remote Host 上既有的設定。
    """
    _stack(engine)
    needs_file = engine != "vllm"
    if model_path and (repo or file):
        raise ValueError("--model-path 與 --repo/--file 只能擇一")
    if file and not repo:
        raise ValueError("--file 必須與 --repo 一起給")
    if repo and needs_file and not file:
        raise ValueError(f"{engine} 從 Hugging Face 下載時，--repo 必須與 --file 一起給")
    if repo and not needs_file and file:
        raise ValueError("vllm 下載整個模型倉庫，不接受 --file")
    extension = {"llama.cpp": ".gguf", "basalt": ".basalt"}.get(engine)
    for value, option in ((model_path, "--model-path"), (file, "--file")):
        if value and extension and not value.endswith(extension):
            raise ValueError(f"{engine} 的 {option} 必須是 {extension} 檔")
    if name and re.fullmatch(r"sk-[A-Za-z0-9_-]{32,}", name.strip()):
        raise ValueError("--name 是模型名稱，給的值看起來像 API Key")
    # v0.1.0 只支援 x86_64；參考腳本以這個變數核對 Remote Host 的架構。
    settings: dict[str, str] = {"EXPECTED_CPU_ARCH": "amd64"}
    if engine != "basalt":
        settings["INFERENCE_ENGINE"] = engine
    if model_path:
        if not model_path.startswith("/"):
            raise ValueError("--model-path 必須是 Remote Host 上的絕對路徑")
        settings |= {"MODEL_SOURCE": "local", "LOCAL_MODEL_PATH": model_path}
    elif repo:
        settings |= {"MODEL_SOURCE": "huggingface", "MODEL_REPO": repo}
        if file:
            settings["MODEL_FILE"] = file
        if revision:
            settings["HF_REVISION"] = revision
        # 貼上的 token 常帶空白或換行；移除 CR、LF 與頭尾空白之後是空的就當作沒有給。
        token = (hf_token or "").replace("\r", "").replace("\n", "").strip()
        if token:
            settings["HF_TOKEN"] = token
    if model_path or repo:
        # 腳本在缺少名稱時會改向終端機詢問，而經 SSH 執行時沒有終端機。
        settings["MODEL_NAME"] = name or "class-llm"
    elif name:
        settings["MODEL_NAME"] = name
    if context is not None:
        settings["CTX_SIZE"] = str(context)
    if parallel is not None:
        settings["PARALLEL"] = str(parallel)
    return settings


_NOT_DEPLOYED = "echo '尚未完成首次部署。請先執行 risu deploy。' >&2; exit 1"

# 沒有指定引擎時，由 Remote Host 上哪一種 Deployment 存在來決定。
_DETECT = f"""
classic={shlex.quote(_CLASSIC.state_file)}; basalt={shlex.quote(_BASALT.state_file)}
if [[ -s $classic && -s $basalt ]]; then
    echo '這台主機同時有兩種部署，請加上 --engine 指定要操作哪一個。' >&2; exit 2
elif [[ -s $basalt ]]; then stack=basalt
elif [[ -s $classic ]]; then stack=classic
else {_NOT_DEPLOYED}
fi
"""


# 傳回 Key 檔的內容；不是一般檔案（不存在、指向不存在的 link、資料夾、FIFO）時不開啟它。
# 回應是 header、路徑、內容；header 之前可能有 login shell 印出的文字。
_KEY_HEADER = "RISU-KEY 1"
_READ_KEY = f"""
printf '{_KEY_HEADER}\\n%s\\n' "$key"
if [[ ! -f $key ]]; then exit 3; fi
cat -- "$key" 2>/dev/null || exit 4
"""
# 可用的 Key 檔內容。字元逐一列出範圍，只含 ASCII。
_USABLE_KEY = re.compile(r"[ \t\r\n]*([A-Za-z0-9_-]+)[ \t\r\n]*")


def run_action(
    transport: Transport,
    action: str,
    settings: Mapping[str, str] | None = None,
    on_output: OutputCallback | None = None,
    engine: str | None = None,
) -> CommandResult:
    """在 Remote Host 上以指定動作執行部署腳本。engine 為 None 時自動判斷。"""
    if action not in ACTIONS:
        raise ValueError(f"不支援的動作：{action}")
    stacks = (_stack(engine),) if engine else (_CLASSIC, _BASALT)
    lines = [ENV_PRELUDE, "set -euo pipefail"]
    for key, value in (settings or {}).items():
        lines.append(f"export {key}={shlex.quote(value)}")
    if (settings or {}).get("MODEL_SOURCE") == "huggingface":
        # 只有要從 Hugging Face 下載模型時，Remote Host 自己的 token 才交給部署腳本。
        lines.append("export HF_TOKEN HUGGING_FACE_HUB_TOKEN")
    if engine:
        lines.append(f"script={shlex.quote(stacks[0].remote_script)}")
    else:
        lines.append(_DETECT)
        lines.append(
            f"if [[ $stack == basalt ]]; then script={shlex.quote(_BASALT.remote_script)}; "
            f"else script={shlex.quote(_CLASSIC.remote_script)}; fi"
        )
    # stdin 接 /dev/null：腳本的子程序不該讀到這段包裝腳本的剩餘內容。
    lines.append(f'exec bash "$script" {action} </dev/null')
    return transport.run_script(
        "\n".join(lines) + "\n",
        files={stack.remote_script: remote_script(stack.script) for stack in stacks},
        on_output=on_output,
    )


class KeyFileError(Exception):
    """Key 檔讀不出可用的 API Key。訊息只有它在 Remote Host 上的路徑，不含內容。

    unreadable 為 True 表示讀取失敗；False 表示檔案不存在或內容不能用。
    """

    def __init__(self, path: str, *, unreadable: bool = False) -> None:
        super().__init__(path)
        self.path = path
        self.unreadable = unreadable


def read_key(transport: Transport, engine: str | None = None) -> CommandResult:
    """讀出 Deployment 的 API Key；它保存在 Remote Host，不在 Operator 的電腦。

    成功時 stdout 只有去掉前後空白的 Key 與一個換行。Key 檔不能用或讀不到時丟出 KeyFileError。
    """
    if engine:
        stack = _stack(engine)
        choose = (
            f"if [[ ! -s {shlex.quote(stack.state_file)} ]]; then {_NOT_DEPLOYED}; fi\n"
            f"key={shlex.quote(stack.key_file)}"
        )
    else:
        choose = (
            _DETECT
            + f"if [[ $stack == basalt ]]; then key={shlex.quote(_BASALT.key_file)}; "
            + f"else key={shlex.quote(_CLASSIC.key_file)}; fi"
        )
    result = transport.run_script(f"{DROP_HUB_TOKENS}\n{choose}\n{_READ_KEY}")
    if result.exit_status not in (0, 3, 4):
        return result
    _, header, answer = result.stdout.partition(f"{_KEY_HEADER}\n")
    if not header:
        raise ProtocolError("讀取 API Key 的回應中找不到 header")
    path, _, content = answer.partition("\n")
    if result.exit_status != 0:
        raise KeyFileError(path, unreadable=result.exit_status == 4)
    usable = _USABLE_KEY.fullmatch(content)
    if usable is None:
        raise KeyFileError(path)
    return replace(result, stdout=usable[1] + "\n")


def run_prepare(
    transport: Transport,
    on_output: OutputCallback | None = None,
    from_source: bool = False,
    engine: str = "llama.cpp",
) -> CommandResult:
    """在 Remote Host 上準備 llama-server，給沒有它的主機用。

    預設下載 llama.cpp 官方預先編譯的 CUDA 12.8 版，約一分鐘；from_source 改成從原始碼建置，
    需要主機已有 nvcc，約十幾分鐘。兩者都不安裝也不更動 NVIDIA 驅動。
    """
    if engine == "vllm":
        name = "prepare_vllm.sh"
    elif engine == "llama.cpp":
        name = "prepare_linux_server.sh" if from_source else "prepare_llama_prebuilt.sh"
    else:
        raise ValueError("prepare 只用於 llama.cpp 與 vllm；basalt 由 deploy 自行安裝")
    path = f"/workspace/risu/{name}"
    script = (
        ENV_PRELUDE
        + "set -euo pipefail\nexport EXPECTED_CPU_ARCH=amd64\n"
        + f"exec bash {shlex.quote(path)} </dev/null\n"
    )
    return transport.run_script(script, files={path: remote_script(name)}, on_output=on_output)

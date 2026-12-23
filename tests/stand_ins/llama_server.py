#!/opt/risu-test/engines/llama-server
"""llama-server 的替身（行為依 llama.cpp b12864：/health 與 /v1/health 公開，其他路徑要 API Key）。"""

import os
import sys

sys.path.insert(0, "/opt/risu-test/lib")
from standin import option, record, serve  # noqa: E402

FLAGS = "--api-key-file --alias --parallel --model --host --port --ctx-size --n-gpu-layers --list-devices"

args = sys.argv[1:]
if "--version" in args:
    print("version: stand-in")
elif "--help" in args:
    print(FLAGS)
elif "--list-devices" in args:
    print("CUDA0: Stand-in GPU")
else:
    record("llama-server", "started")
    model, alias = option(args, "--model"), option(args, "--alias")
    if not os.path.isfile(model):
        sys.exit(f"model not found: {model}")
    # llama.cpp b12864 common/arg.cpp：逐行讀取，只以 LF 分行，略過空行與 # 開頭的行，不修剪空白。
    with open(option(args, "--api-key-file"), newline="") as file:
        keys = [line for line in file.read().split("\n") if line and not line.startswith("#")]
    listed = {"object": "list", "data": [{"id": alias, "object": "model"}]}
    pages = {
        "/health": {"status": "ok"},
        "/v1/health": {"status": "ok"},
        "/props": {"model_alias": alias, "model_path": model},
        "/v1/models": listed,
    }
    serve(
        "llama-server", option(args, "--host"), int(option(args, "--port")), alias, keys,
        lambda path: path not in ("/health", "/v1/health"), pages,
    )

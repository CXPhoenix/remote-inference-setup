#!/opt/risu-test/engines/vllm
"""vllm 的替身（行為依 vLLM 0.24.0：只有 /v1 要 API Key，模型清單的 root 是模型路徑）。"""

import os
import sys

sys.path.insert(0, "/opt/risu-test/lib")
from standin import option, record, serve  # noqa: E402

FLAGS = (
    "--host --port --served-model-name --max-model-len --max-num-seqs --load-format --api-key "
    "--kv-cache-memory-bytes --gpu-memory-utilization"
)

args = sys.argv[1:]
if "--version" in args:
    print("version: stand-in")
elif args[:1] == ["serve"] and args[1].startswith("--help"):
    print(FLAGS)
else:
    record("vllm", "started")
    path, name = args[1], option(args, "--served-model-name")
    if not os.path.isfile(os.path.join(path, "config.json")):
        sys.exit(f"model not found: {path}")
    listed = {"object": "list", "data": [{"id": name, "object": "model", "root": path}]}
    serve(
        "vllm", option(args, "--host"), int(option(args, "--port")), name,
        [os.environ["VLLM_API_KEY"]], lambda route: route.startswith("/v1"),
        {"/health": {}, "/v1/models": listed},
    )

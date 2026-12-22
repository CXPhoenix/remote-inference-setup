#!/opt/risu-test/engines/basalt
"""basalt 的替身（行為依 Basalt v0.10.0：/health 公開，/props 與 /v1 要 API Key）。

/health 不需要 Key 的依據：Basalt v0.10.0 serve/handler.py 的 do_GET，第 497 行的
`path in ("/health", "/api/health")` 分支沒有呼叫 _authorized()。
"""

import json
import os
import sys

sys.path.insert(0, "/opt/risu-test/lib")
from standin import option, record, serve  # noqa: E402

args = sys.argv[1:]
if args[0] in ("doctor", "--version"):
    print("stand-in basalt: ok")
else:
    record("basalt", "started")
    with open(option(args, "--config")) as file:
        config = json.load(file)
    with open(option(args, "--api-key-file")) as file:
        keys = file.read().split()
    model, alias = config["models"][0]["model"], config["models"][0]["alias"]
    if not os.path.isfile(model):
        sys.exit(f"model not found: {model}")
    health = {"status": "ok", "loaded": True}
    pages = {
        "/health": health,
        "/api/health": health,
        "/props": {"model_alias": alias, "model_path": model},
        "/v1/models": {"object": "list", "data": [{"id": alias, "object": "model"}]},
    }
    server = config["server"]
    serve(
        "basalt", server["host"], server["port"], alias, keys,
        lambda path: path not in ("/health", "/api/health"), pages,
    )

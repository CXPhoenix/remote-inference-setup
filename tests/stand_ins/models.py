"""測試用模型的內容：下載站替身的三個 repo（各有兩個版本）與主機上的本機模型。"""

import json
import struct

OLDER, NEWER = "1" * 40, "2" * 40


def _gguf(tag: str) -> bytes:
    return b"GGUF" + struct.pack("<I", 3) + f"risu test gguf {tag}".encode()


def _transformers(tag: str) -> dict[str, bytes]:
    payload = f"risu test weights {tag}".encode()
    tensor = {"dtype": "U8", "shape": [len(payload)], "data_offsets": [0, len(payload)]}
    header = json.dumps({"weight": tensor}).encode()
    return {
        "config.json": b'{"model_type": "risu-test"}',
        "tokenizer.json": b'{"version": "1.0"}',
        "model.safetensors": struct.pack("<Q", len(header)) + header + payload,
    }


def _basalt(tag: str) -> bytes:
    return f"risu test basalt {tag}".encode()


REPOS = {
    "risu-test/llama": {c: {"model.gguf": _gguf(c[0])} for c in (OLDER, NEWER)},
    "risu-test/vllm": {c: _transformers(c[0]) for c in (OLDER, NEWER)},
    "risu-test/basalt": {c: {"model.basalt": _basalt(c[0])} for c in (OLDER, NEWER)},
}

# 主機上 /models 底下的檔案。
LOCAL = {
    "local.gguf": _gguf("local"),
    "local.basalt": _basalt("local"),
    **{f"local-transformers/{name}": data for name, data in _transformers("local").items()},
}

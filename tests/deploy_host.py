"""部署用的測試容器要放進去的東西：下載快取、替身與本機模型。"""

import hashlib
import io
import os
import shutil
import tarfile
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from stand_ins import models

_TESTS = Path(__file__).parent
_STAND_INS = _TESTS / "stand_ins"
_PACKAGES = "/opt/risu-test/packages"
HUB_ENDPOINT = "http://127.0.0.1:8099"

# 解開 tar 之後在容器裡執行。引擎替身是 Python 程式；直譯器複製一份並以引擎命名，
# 程序的 exe 與 comm 才會是引擎的名稱。
UNPACK = (
    "tar -x -C / && mkdir -p /opt/risu-test/engines /opt/risu-test/log /opt/risu-test/behaviour && "
    "for name in llama-server vllm basalt; do cp /usr/bin/python3.12 /opt/risu-test/engines/$name; done"
)

_PIP_CONF = f"[global]\nno-index = true\nfind-links = {_PACKAGES}\n"
_UV_TOML = f'no-index = true\nfind-links = ["{_PACKAGES}"]\n'


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_cached(path: Path) -> bytes:
    """讀快取檔。另一個 worker 正在替換同名檔時，Windows 會短暫拒絕開啟，所以重試約 2 秒。"""
    for _ in range(20):
        try:
            return path.read_bytes()
        except PermissionError:
            time.sleep(0.1)
    return path.read_bytes()


def _fetch(folder: Path, sha256: str, url: str) -> bytes:
    name = url.rsplit("/", 1)[1]
    path = folder / name
    if path.exists():
        data = _read_cached(path)
        if _sha256(data) != sha256:
            raise RuntimeError(f"快取檔的 SHA-256 不符，請刪除後重跑：{path}")
        return data
    part = folder / f"{name}.{os.getpid()}.part"
    try:
        with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as out:
            shutil.copyfileobj(response, out)
        data = part.read_bytes()
        if _sha256(data) != sha256:
            raise RuntimeError(f"下載內容的 SHA-256 不符：{url}")
        try:
            part.replace(path)
        except PermissionError:
            # 多個 worker 同時下載同一個檔案時，Windows 不讓人替換別人正開著的檔案；
            # 已經有人放好就不必再放，手上這份的雜湊已比對過。
            if not path.exists():
                raise
    finally:
        part.unlink(missing_ok=True)
    return data


def fetch_downloads(folder: Path) -> dict[str, bytes]:
    """取得 downloads.txt 列出的每個檔案（檔名 -> 內容），每次使用都比對雜湊。"""
    lines = (_TESTS / "downloads.txt").read_text("utf-8").splitlines()
    wanted = [line.split() for line in lines if line and not line.startswith("#")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        contents = pool.map(lambda entry: _fetch(folder, *entry), wanted)
        return {url.rsplit("/", 1)[1]: data for (_, url), data in zip(wanted, contents)}


def build_files(downloads: dict[str, bytes], nvidia_smi: bytes) -> bytes:
    """每個部署用容器都要有的檔案，打包成解在 / 底下的 tar。"""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:

        def add(path: str, data: bytes, mode: int = 0o644) -> None:
            entry = tarfile.TarInfo(path.lstrip("/"))
            entry.size, entry.mode = len(data), mode
            tar.addfile(entry, io.BytesIO(data))

        # 這些資料夾由部署腳本建立時是 700，先建好同樣權限的，不讓 tar 用預設權限補出來。
        for path in ("workspace/student-llm/cache", "workspace/basalt-llm", "workspace/basalt-llm/cache"):
            entry = tarfile.TarInfo(path)
            entry.type, entry.mode = tarfile.DIRTYPE, 0o700
            tar.addfile(entry)

        for name, data in downloads.items():
            if name.startswith("caddy_"):
                for app in ("student-llm", "basalt-llm"):
                    add(f"/workspace/{app}/cache/{name}", data)
                continue
            if name.startswith("uv-"):
                with zipfile.ZipFile(io.BytesIO(data)) as wheel:
                    (binary,) = [n for n in wheel.namelist() if n.endswith(".data/scripts/uv")]
                    add("/usr/local/bin/uv", wheel.read(binary), 0o755)
            else:
                add(f"{_PACKAGES}/{name}", data)
        add("/etc/pip.conf", _PIP_CONF.encode())
        add("/etc/uv/uv.toml", _UV_TOML.encode())
        add("/usr/local/bin/nvidia-smi", nvidia_smi, 0o755)
        # 讓部署腳本認為主機已有 CUDA 13 的 cuBLAS。
        for library in ("libcublas.so.13", "libcublasLt.so.13"):
            add(f"/usr/local/cuda-13.0/lib64/{library}", b"")
        add("/opt/risu-test/lib/standin.py", (_STAND_INS / "standin.py").read_bytes())
        add("/usr/local/bin/llama-server", (_STAND_INS / "llama_server.py").read_bytes(), 0o755)
        add("/usr/local/bin/vllm", (_STAND_INS / "vllm.py").read_bytes(), 0o755)
        add("/opt/basalt/bin/basalt", (_STAND_INS / "basalt.py").read_bytes(), 0o755)
        add("/opt/basalt/pyproject.toml", (_STAND_INS / "basalt_pyproject.toml").read_bytes())
        add("/opt/risu-test/hub.py", (_STAND_INS / "hub.py").read_bytes())
        add("/opt/risu-test/recorder.py", (_STAND_INS / "recorder.py").read_bytes())
        add("/opt/risu-test/hub/main", models.NEWER.encode())
        for repo, commits in models.REPOS.items():
            for commit, files in commits.items():
                for name, data in files.items():
                    add(f"/opt/risu-test/hub/repos/{repo}/{commit}/{name}", data)
        for name, data in models.LOCAL.items():
            add(f"/models/{name}", data)
    return buffer.getvalue()

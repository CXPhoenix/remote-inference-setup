"""模型下載站替身：只在容器的 loopback 上，提供 huggingface_hub 下載時用到的路由。

內容放在 ROOT/repos/<owner>/<name>/<commit>/；main 指向哪一個 commit 每次請求都從 ROOT/main 讀。
"""

import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path("/opt/risu-test/hub")


def commit_of(revision):
    return (ROOT / "main").read_text().strip() if revision == "main" else revision


def files_of(repo, commit):
    folder = ROOT / "repos" / repo / commit
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send(self, status, body, headers=()):
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, body):
        self.send(200, json.dumps(body).encode(), [("Content-Type", "application/json")])

    def do_GET(self):
        parts = unquote(urlsplit(self.path).path).strip("/").split("/")
        if ".." in parts or "" in parts:
            return self.send(404, b"{}")
        if parts[:2] == ["api", "models"] and len(parts) >= 4:
            repo, rest = "/".join(parts[2:4]), parts[4:]
            commit = commit_of(rest[1] if len(rest) > 1 else "main")
            files = files_of(repo, commit)
            if not files:
                return self.send(404, b"{}")
            if rest[:1] == ["tree"]:
                return self.send_json([
                    {"type": "file", "path": name, "size": len(data), "oid": hashlib.sha1(data).hexdigest()}
                    for name, data in files.items()
                ])
            return self.send_json({
                "id": repo, "sha": commit, "siblings": [{"rfilename": name} for name in files],
                "private": False, "tags": [], "downloads": 0, "likes": 0,
            })
        if parts[2:3] == ["resolve"] and len(parts) >= 5:
            commit = commit_of(parts[3])
            data = files_of("/".join(parts[:2]), commit).get("/".join(parts[4:]))
            if data is not None:
                etag = f'"{hashlib.sha1(data).hexdigest()}"'
                return self.send(200, data, [("X-Repo-Commit", commit), ("ETag", etag)])
        self.send(404, b"{}")

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", 8099), Handler).serve_forever()

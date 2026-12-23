"""假的 proxy：127.0.0.1:8098 收到的任何連線都記一個事件，回 502 後關閉。"""

import socketserver
import sys

sys.path.insert(0, "/opt/risu-test/lib")
from standin import record  # noqa: E402


class Handler(socketserver.StreamRequestHandler):
    timeout = 5

    def handle(self):
        lines = []
        try:
            # 讀完標頭再關閉，client 才收得到回應。
            while (line := self.rfile.readline(65536)) not in (b"", b"\r\n", b"\n"):
                lines.append(line)
        except OSError:
            pass
        record("recorder", "request", line=lines[0].decode("latin-1").strip() if lines else "")
        self.wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")


socketserver.ThreadingTCPServer.allow_reuse_address = True
with socketserver.ThreadingTCPServer(("127.0.0.1", 8098), Handler) as server:
    record("recorder", "listening")
    server.serve_forever()

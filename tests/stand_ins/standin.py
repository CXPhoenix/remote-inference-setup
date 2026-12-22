"""三個引擎替身共用的部分：事件紀錄、API Key 檢查與 OpenAI 相容的回應。"""

import json
import signal
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG = "/opt/risu-test/log"
BEHAVIOUR = "/opt/risu-test/behaviour"


def behaviour(name):
    """測試放的行為檔內容；沒有這個檔是 None。"""
    try:
        with open(f"{BEHAVIOUR}/{name}") as file:
            return file.read().strip()
    except FileNotFoundError:
        return None


def record(engine, event):
    """事件紀錄只記事件名稱與時間，不記 Key。

    時間用 monotonic clock：Docker 虛擬機器的牆鐘會被校時往回調，量間隔會不準。
    """
    with open(f"{LOG}/{engine}.jsonl", "a") as log:
        log.write(json.dumps({"event": event, "time": time.monotonic()}) + "\n")


def option(args, name):
    return args[args.index(name) + 1]


def serve(engine, host, port, alias, keys, needs_key, pages):
    """needs_key(path) 決定哪些路徑要帶 Key；pages 是 GET 路徑對應的回應內容。"""

    class Handler(BaseHTTPRequestHandler):
        def send(self, status, data, content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def reply(self, status, body):
            self.send(status, json.dumps(body).encode())

        def authorized(self):
            return self.headers.get("Authorization", "") in ["Bearer " + key for key in keys]

        def do_GET(self):
            if needs_key(self.path) and not self.authorized():
                self.reply(401, {"error": "unauthorized"})
            elif self.path in pages:
                self.reply(200, pages[self.path])
            else:
                self.reply(404, {})

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if needs_key(self.path) and not self.authorized():
                return self.reply(401, {"error": "unauthorized"})
            if self.path != "/v1/chat/completions":
                return self.reply(404, {})
            record(engine, "chat")
            delay = behaviour("reply-delay")
            if delay:
                time.sleep(float(delay))
            if json.loads(body).get("stream"):
                chunk = {"model": alias, "choices": [{"delta": {"content": "OK"}}]}
                events = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n"
                return self.send(200, events.encode(), "text/event-stream")
            message = {"role": "assistant", "content": "OK"}
            self.reply(200, {"model": alias, "choices": [{"message": message}]})

        def log_message(self, *args):
            pass

    # 永遠不開始監聽；SIGTERM 仍照預設結束行程。
    while behaviour("never-listen") is not None:
        signal.pause()
    server = ThreadingHTTPServer((host, port), Handler)
    record(engine, "listening")
    server.serve_forever()

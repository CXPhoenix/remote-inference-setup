"""替身共用的行為檔與事件紀錄，以及三個引擎替身的 API Key 檢查與 OpenAI 相容回應。"""

import ctypes
import json
import os
import signal
import threading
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


def record(engine, event, **details):
    """記下事件名稱、時間與 details（真假值或 HTTP 方法），不記 Key 與 token。

    時間是容器的 monotonic clock，和 probes.clock() 同一個時鐘。
    """
    with open(f"{LOG}/{engine}.jsonl", "a") as log:
        log.write(json.dumps({"event": event, "time": time.monotonic(), **details}) + "\n")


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
            if self.path == "/health":
                record(engine, "health", authorization="Authorization" in self.headers)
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
            stream = bool(json.loads(body).get("stream"))
            record(engine, "chat", stream=stream)
            delay = behaviour("reply-delay") or (stream and behaviour("stream-delay"))
            if delay:
                time.sleep(float(delay))
            text = behaviour("reply-text")
            if text is not None:
                return self.send(200, text.encode(), "text/plain; charset=utf-8")
            if stream:
                chunk = {"model": alias, "choices": [{"delta": {"content": "OK"}}]}
                events = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n"
                return self.send(200, events.encode(), "text/event-stream")
            message = {"role": "assistant", "content": "OK"}
            self.reply(200, {"model": alias, "choices": [{"message": message}]})

        def log_message(self, *args):
            pass

    # 永遠不開始監聽；SIGTERM 仍照預設結束程序。
    while behaviour("never-listen") is not None:
        signal.pause()
    server = ThreadingHTTPServer((host, port), Handler)
    record(engine, "listening")
    linger = behaviour("linger")
    if linger is None:
        server.serve_forever()
    else:
        _serve_and_linger(engine, server, float(linger))


def _serve_and_linger(engine, server, seconds):
    """收到 SIGTERM 時主執行緒先結束，另一個執行緒繼續監聽 seconds 秒，程序才結束。"""
    threading.Thread(target=server.serve_forever).start()

    def end_main_thread(signum, frame):
        record(engine, "ending")
        threading.Timer(seconds, os._exit, args=(0,)).start()
        # x86_64 的 syscall 60（exit）只結束呼叫它的執行緒，不是整個程序。
        ctypes.CDLL(None).syscall(60, 0)

    signal.signal(signal.SIGTERM, end_main_thread)
    while True:
        signal.pause()

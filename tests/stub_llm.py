"""Máy chủ giả lập API Claude, để chạy đúng đường mã thật của SDK mà không tốn phí."""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class StubLLM:
    def __init__(self):
        self.mode, self.requests, self.draft = "ok", [], None
        stub = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): ...

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                stub.requests.append(body)
                if stub.mode == "timeout":
                    time.sleep(1.5)
                code = {"429": 429, "500": 500}.get(stub.mode, 200)
                if code != 200:
                    out = {"type": "error", "error": {"type": "api_error", "message": "stub"}}
                else:
                    out = stub.message(body)
                data = json.dumps(out).encode()
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # phía gọi đã hết giờ chờ

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def message(self, body):
        prompt = body["messages"][-1]["content"]
        first = re.search(r'"id": "([\w-]+)",\s+"source": "(\w+)"', prompt)
        draft = self.draft or {"refused": False, "parts": [
            {"text": "Câu trả lời giả lập.", "source": first[2], "chunk_ids": [first[1]]}]}
        text = "không phải JSON" if self.mode == "bad_json" else json.dumps(draft)
        return {"id": "msg_stub", "type": "message", "role": "assistant", "model": body["model"],
                "content": [{"type": "text", "text": text}], "stop_sequence": None,
                "stop_reason": "max_tokens" if self.mode == "cut" else "end_turn",
                "usage": {"input_tokens": 100, "output_tokens": 20}}

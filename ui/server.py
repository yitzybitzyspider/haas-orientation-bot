#!/usr/bin/env python3
"""Local chat UI for the orientation bot.

Serves a single-page chat app. Questions are queued as files under queue/pending/;
the live Claude Code session watches the queue, writes queue/answered/<id>.json,
and this server long-polls for the answer. No API key or CLI needed — the
attending session is the model.
"""
import json
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.dirname(os.path.abspath(__file__))
PENDING = os.path.join(ROOT, "queue", "pending")
ANSWERED = os.path.join(ROOT, "queue", "answered")
PORT = 8765
ANSWER_TIMEOUT = 240  # seconds to wait for the attending session


def ask_claude(question, session_id=None):
    os.makedirs(PENDING, exist_ok=True)
    os.makedirs(ANSWERED, exist_ok=True)
    qid = uuid.uuid4().hex[:12]
    tmp = os.path.join(PENDING, f".{qid}.tmp")
    with open(tmp, "w") as f:
        json.dump({"id": qid, "question": question, "ts": time.time()}, f)
    os.rename(tmp, os.path.join(PENDING, f"{qid}.json"))
    answer_path = os.path.join(ANSWERED, f"{qid}.json")
    deadline = time.time() + ANSWER_TIMEOUT
    while time.time() < deadline:
        if os.path.exists(answer_path):
            with open(answer_path) as f:
                return json.load(f)["answer"], qid
        time.sleep(0.4)
    raise RuntimeError(
        "No answer arrived — the attending Claude session may have ended. "
        "Ask in the Claude Code chat to restart the orientation-bot watcher."
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(fmt % args)

    def _send(self, code, body, ctype="application/json"):
        payload = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(UI, "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        else:
            self._send(404, '{"error":"not found"}')

    def do_POST(self):
        if self.path != "/ask":
            return self._send(404, '{"error":"not found"}')
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length))
        try:
            answer, sid = ask_claude(req["question"], req.get("session_id"))
            self._send(200, json.dumps({"answer": answer, "session_id": sid}))
        except Exception as e:  # surface the failure to the UI
            self._send(500, json.dumps({"error": str(e)}))


if __name__ == "__main__":
    print(f"Orientation bot UI on http://localhost:{PORT} (repo: {ROOT})")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

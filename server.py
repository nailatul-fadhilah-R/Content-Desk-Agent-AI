"""Local web server: python server.py, then open http://127.0.0.1:8000"""
import json, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from agent import ROOT, MODEL, OLLAMA, Run, http_json, run_pipeline

RUNS, LOCK = {}, threading.Lock()
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"), "/app.js": ("app.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in FILES:
            name, kind = FILES[self.path]
            return self.send(200, (ROOT / "static" / name).read_bytes(), kind)
        if self.path == "/api/health":
            try:
                names = [m["name"] for m in http_json(OLLAMA + "/api/tags", timeout=5)["models"]]
                return self.send(200, {"ready": MODEL in names, "model": MODEL})
            except Exception:
                return self.send(200, {"ready": False, "model": MODEL})
        run = RUNS.get(self.path.removeprefix("/api/run/"))
        self.send(200 if run else 404, run.state if run else {"error": "Not found"})

    def do_POST(self):
        if self.path != "/api/run" or self.headers.get("Content-Type") != "application/json":
            return self.send(400, {"error": "Bad request"})
        try:
            body = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 5000)))
            topic = str(body["topic"]).strip()[:120]
            assert topic
        except Exception:
            return self.send(400, {"error": "Enter a topic."})
        with LOCK:
            if any(r.state["status"] == "running" for r in RUNS.values()):
                return self.send(409, {"error": "A run is already in progress."})
            run_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
            run = RUNS[run_id] = Run(run_id)
        threading.Thread(target=run_pipeline, args=(run, topic, bool(body.get("audit"))), daemon=True).start()
        self.send(202, {"id": run_id})


if __name__ == "__main__":
    print("Open http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()

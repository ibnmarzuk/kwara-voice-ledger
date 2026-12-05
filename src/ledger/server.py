"""Tiny stdlib web server: serves web/ and a JSON API. Run: python -m ledger.server"""
import json, os, sqlite3, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from . import db, service

WEB = Path(__file__).resolve().parents[2] / "web"
DB_PATH = os.environ.get("LEDGER_DB", "ledger.db")
LOCK = threading.Lock()

def with_con(fn):
    with LOCK:
        con = db.connect(DB_PATH)
        try:
            return fn(con)
        finally:
            con.close()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(WEB), **kw)

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/state":
            return self._json(with_con(db.state))
        super().do_GET()

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 4000:
                return self._json({"error": "message too long"}, 413)
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json({"error": "bad request"}, 400)
        if self.path == "/api/message":
            text = str(data.get("text", "")).strip()
            if not text:
                return self._json({"error": "empty message"}, 400)
            try:
                res = with_con(lambda c: {**service.handle(c, text), "state": db.state(c)})
            except Exception as err:  # model/network failure: tell the UI, keep serving
                return self._json({"error": f"could not read that message ({type(err).__name__})"}, 502)
            return self._json(res)
        if self.path == "/api/reset":
            with_con(db.reset)
            return self._json({"state": with_con(db.state)})
        self._json({"error": "not found"}, 404)

def main():
    port = int(os.environ.get("PORT", 8000))
    print(f"Sola running on http://127.0.0.1:{port}  (extraction: {'AI' if os.environ.get('ANTHROPIC_API_KEY') else 'offline rules'})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

if __name__ == "__main__":
    main()

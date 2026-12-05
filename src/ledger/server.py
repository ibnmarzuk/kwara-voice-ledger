"""Tiny stdlib web server for local use: serves public/ and the same stateless API as Vercel.
Run: python -m ledger.server"""
import json, os
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from . import service

WEB = Path(__file__).resolve().parents[2] / "public"

def respond(body: dict):
    """Shared by the local server and api/message.py. Returns (status, payload)."""
    text = str(body.get("text", "")).strip()[:500]
    try:
        return 200, service.stateless(body.get("events", []), text)
    except ValueError as err:
        return 400, {"error": str(err)}
    except Exception as err:  # model/network failure: tell the UI, keep serving
        return 502, {"error": f"could not read that message ({type(err).__name__})"}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(WEB), **kw)

    def do_POST(self):
        if self.path != "/api/message":
            return self._json(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length", 0))
        if n > 100_000:
            return self._json(413, {"error": "request too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json(400, {"error": "bad request"})
        self._json(*respond(body))

    def _json(self, status, obj):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

def main():
    port = int(os.environ.get("PORT", 8000))
    print(f"Sola running on http://127.0.0.1:{port}  (extraction: {'AI' if os.environ.get('ANTHROPIC_API_KEY') else 'offline rules'})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

if __name__ == "__main__":
    main()

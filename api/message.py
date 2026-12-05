"""Vercel serverless function: POST /api/message. Stateless; see ledger.service.stateless."""
import json, os, sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from ledger.server import respond  # noqa: E402

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > 100_000:
            status, out = 413, {"error": "request too large"}
        else:
            try:
                status, out = respond(json.loads(self.rfile.read(n) or b"{}"))
            except ValueError:
                status, out = 400, {"error": "bad request"}
        data = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

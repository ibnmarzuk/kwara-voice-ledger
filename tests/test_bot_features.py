import json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import pytest
from ledger import db
from ledger.telegram_bot import Bot

def msg(chat, **kw): return {"update_id": 1, "message": {"chat": {"id": chat}, **kw}}

@pytest.fixture
def bot(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sent = []
    b = Bot(data_dir=tmp_path, summary_hour=0,
            call=lambda m, **p: sent.append((p["chat_id"], p["text"])) if m == "sendMessage" else None)
    b.sent = sent
    return b

def seed(bot, chat=1):
    bot.handle(msg(chat, text="bought 10 bags of rice for 100000"))
    bot.handle(msg(chat, text="sold 8 bags of rice to Mama Tunde on credit, 120000 naira"))
    bot.handle(msg(chat, text="sold 1 bag of rice for N15000"))

def test_summary_shows_today_debts_and_low_stock(bot):
    seed(bot); bot.handle(msg(1, text="/summary")); out = bot.sent[-1][1]
    assert "2 sales" in out and "₦15,000" in out and "Mama Tunde: ₦120,000" in out and "rice: 1" in out

def test_lowstock_threshold_is_configurable(bot):
    seed(bot)
    bot.handle(msg(1, text="/lowstock 0")); bot.handle(msg(1, text="/summary"))
    assert "Running low" not in bot.sent[-1][1]
    bot.handle(msg(1, text="/lowstock x")); assert "Say a number" in bot.sent[-1][1]

def test_remind_exact_partial_unknown(bot):
    seed(bot)
    bot.handle(msg(1, text="/remind tunde")); out = bot.sent[-1][1]
    assert "₦120,000" in out and "Pidgin:" in out
    bot.handle(msg(1, text="/remind Ade")); assert "no debt" in bot.sent[-1][1]
    bot.handle(msg(1, text="/remind")); assert "Say who" in bot.sent[-1][1]

def test_daily_summary_sent_once_and_respects_opt_out(bot):
    seed(bot); seed(bot, chat=2); bot.handle(msg(2, text="/daily off"))
    bot.sent.clear(); bot.tick(); bot.tick()
    assert [c for c, _ in bot.sent] == [1] and bot.sent[0][1].startswith("Evening summary")

def test_no_summary_before_the_hour(bot):
    seed(bot); bot.summary_hour = 24; bot.sent.clear(); bot.tick(); assert bot.sent == []

def test_idle_chat_gets_no_summary(bot):
    bot.handle(msg(3, text="/book")); bot.sent.clear(); bot.tick(); assert bot.sent == []

def test_real_http_polling_loop_against_fake_telegram(tmp_path, monkeypatch):
    """Runs Bot._call/_fetch and run() over real HTTP, with a local server standing in for Telegram."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1"); monkeypatch.setenv("no_proxy", "127.0.0.1")
    replies, queue = [], [[{"update_id": 7, "message": {"chat": {"id": 5}, "text": "sold 1 bag of rice for N15000"}}], []]
    seen_offsets = []
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/botTOKEN/getUpdates":
                seen_offsets.append(body["offset"]); res = queue.pop(0) if queue else []
            elif self.path == "/botTOKEN/sendMessage":
                replies.append(body["text"]); res = {}
            else:
                self.send_response(404); self.end_headers(); return
            out = json.dumps({"ok": True, "result": res}).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        Bot("TOKEN", tmp_path, base=f"http://127.0.0.1:{srv.server_port}", summary_hour=24).run(max_polls=2)
    finally:
        srv.shutdown()
    assert replies and "Recorded" in replies[0]
    assert seen_offsets == [0, 8]          # offset advanced past the handled update

def test_plain_wording_for_one_sale_and_unknown_stock(bot):
    bot.handle(msg(1, text="sold 1 bag of rice for N15000"))
    bot.handle(msg(1, text="/summary")); out = bot.sent[-1][1]
    assert "1 sale ·" in out and "1 sales" not in out
    assert "count unknown" in out and "-1" not in out
    bot.handle(msg(1, text="/stock")); assert "count unknown" in bot.sent[-1][1]

def test_help_is_short_and_more_lists_the_rest(bot):
    bot.handle(msg(1, text="/start")); help_lines = bot.sent[-1][1].splitlines()
    assert len(help_lines) <= 14 and "/lowstock" not in bot.sent[-1][1]
    bot.handle(msg(1, text="/more")); assert "/lowstock" in bot.sent[-1][1] and "/delete_my_data" in bot.sent[-1][1]

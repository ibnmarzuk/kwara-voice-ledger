"""Telegram front end. Each chat gets its own private ledger file. Run: python -m ledger.telegram_bot
Env: TELEGRAM_BOT_TOKEN (required), ANTHROPIC_API_KEY (AI reader), OPENAI_API_KEY (voice notes),
STT_LANGUAGE (e.g. yo), BOT_DATA_DIR (default ./data), ALLOWED_CHAT_IDS (optional, comma separated)."""
import json, os, time, urllib.request
from pathlib import Path
from . import db, service, transcribe

REMIND_STOCK = 3
def plural(n, word): return f"{n} {word}{'' if n == 1 else 's'}"

def fmt_stock_line(item, units):
    if units < 0:
        return f"  {item}: count unknown (tell me when you buy {item})"
    return f"  {item}: {units}"

HELP = ("Hello! I am Sola, your shop book.\n\n"
        "Tell me what happened, by voice note or text:\n"
        "• Sold 2 bags of rice to Mama Tunde on credit, 30000 naira\n"
        "• Mama Tunde paid 10000\n"
        "• Bought 20 cartons of indomie for 40000\n\n"
        "/book  everything at a glance\n/debts  who owes you\n/summary  today's sales\n"
        "/remind Mama Tunde  a message to send her\n/undo  remove the last entry\n/more  other settings")

MORE = ("/stock  what is left\n/lowstock 5  warn me when an item is 5 or fewer\n"
        "/daily off  stop the evening summary (/daily on to resume)\n/delete_my_data  erase your book")

def naira(n): return "₦{:,}".format(n or 0)

def fmt_event(e):
    who = f" · {e['customer']}" if e.get("customer") else ""
    if e["kind"] == "payment":
        return f"Payment {naira(e['amount'])}{who}"
    amt = "amount not said" if e.get("amount") is None else naira(e["amount"])
    label = "Sale" if e["kind"] == "sale" else "Restock"
    credit = " (on credit)" if e.get("on_credit") else ""
    return f"{label}: {e.get('qty') or '?'} × {e['item']}{who} · {amt}{credit}"

def fmt_book(con):
    s = db.state(con); t = s["totals"]
    out = [f"Cash sales {naira(t['cash'])} · On credit {naira(t['credit'])} · Collected {naira(t['collected'])}", "",
           "Who owes you:"] + ([f"  {c}: {naira(n)}" for c, n in s["debts"].items()] or ["  nobody"]) + ["", "Stock:"]
    out += [fmt_stock_line(i, u) for i, u in s["stock"].items()] or ["  nothing recorded"]
    return "\n".join(out)

def fmt_summary(con):
    t = db.today(con); thr = int(db.get_setting(con, "low_stock", REMIND_STOCK))
    out = [f"Today: {plural(t['sales'], 'sale')} · cash {naira(t['cash'])} · on credit {naira(t['credit'])} · collected {naira(t['collected'])}",
           "", "Biggest debts:"]
    top = list(db.debts(con).items())[:3]
    out += [f"  {c}: {naira(n)}" for c, n in top] or ["  nobody owes you"]
    low = db.low_stock(con, thr)
    if low:
        out += ["", f"Running low ({thr} or fewer):"] + [fmt_stock_line(i, u) for i, u in low.items()]
    return "\n".join(out)

def fmt_remind(con, name):
    d = db.debts(con); name = name.strip().lower()
    hits = {c: n for c, n in d.items() if name and name in c.lower()}
    if not name: return "Say who: /remind Mama Tunde"
    if not hits: return f"I found no debt for “{name}”. Type /debts to see who owes you."
    if len(hits) > 1: return "Which one? " + ", ".join(hits) + "\nType /remind and the full name."
    (c, n), = hits.items()
    return (f"{c} owes you {naira(n)}. Copy and send:\n\n"
            f"English: Good day {c}, a small reminder that your balance with me is {naira(n)}. Thank you.\n\n"
            f"Pidgin: How far {c}, small reminder say your balance with me na {naira(n)}. Thank you.")

class Bot:
    def __init__(self, token="", data_dir="data", call=None, fetch=None, transcriber=None, allowed=None, base=None, summary_hour=None):
        self.token, self.dir, self.allowed = token, Path(data_dir), allowed
        self.base = (base or os.environ.get("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")
        self.summary_hour = int(os.environ.get("SUMMARY_HOUR", 20)) if summary_hour is None else summary_hour
        self.stop = False
        self.call = call or self._call
        self.fetch = fetch or self._fetch
        self.transcriber = transcriber
        self.offset = 0

    # --- Telegram HTTP (replaced by fakes in tests) ---
    def _call(self, method, **params):
        req = urllib.request.Request(f"{self.base}/bot{self.token}/{method}",
                                     data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)["result"]

    def _fetch(self, file_path):
        with urllib.request.urlopen(f"{self.base}/file/bot{self.token}/{file_path}", timeout=60) as r:
            return r.read()

    # --- logic ---
    def path(self, chat_id): return self.dir / f"chat_{int(chat_id)}.db"
    def con(self, chat_id):
        self.dir.mkdir(parents=True, exist_ok=True)
        return db.connect(str(self.path(chat_id)))
    def say(self, chat_id, text): self.call("sendMessage", chat_id=chat_id, text=text)

    def handle(self, update):
        msg = update.get("message")
        if not msg: return
        chat_id = msg["chat"]["id"]
        if self.allowed and chat_id not in self.allowed: return
        text = (msg.get("text") or "").strip()
        voice = msg.get("voice") or msg.get("audio")
        if text.startswith("/"):
            parts = text.split()
            return self.command(chat_id, parts[0].split("@")[0].lower(), parts[1:])
        if voice:
            if not self.transcriber:
                return self.say(chat_id, "Voice notes are not switched on yet. Please type it for now.")
            try:
                f = self.call("getFile", file_id=voice["file_id"])
                text = self.transcriber(self.fetch(f["file_path"]))
            except Exception:
                return self.say(chat_id, "I could not get that voice note. Please try again or type it.")
            if not text:
                return self.say(chat_id, "I could not hear anything clear. Please say it again, closer to the phone.")
            self.say(chat_id, f"I heard: “{text}”")
        if not text:
            return self.say(chat_id, "Send me a voice note or text. Type /help to see examples.")
        self.record(chat_id, text)

    def record(self, chat_id, text):
        con = self.con(chat_id)
        try:
            res = service.handle(con, text)
        except Exception:
            return self.say(chat_id, "Sorry, I could not read that. Please try again.")
        finally:
            con.close()
        lines = [fmt_event(e) for e in res["recorded"]]
        lines += [f"Not recorded ({s['reason']}). Please say it again with that detail." for s in res["skipped"]]
        if not lines:
            return self.say(chat_id, "I did not find a sale, purchase or payment there. Type /help for examples.")
        head = "Recorded:\n" if res["recorded"] else ""
        tail = "\n\nWrong? Send /undo." if res["recorded"] else ""
        self.say(chat_id, head + "\n".join(lines) + tail)

    def command(self, chat_id, cmd, args=()):
        if cmd in ("/start", "/help"): return self.say(chat_id, HELP)
        if cmd == "/more": return self.say(chat_id, MORE)
        if cmd == "/delete_my_data":
            self.path(chat_id).unlink(missing_ok=True)
            return self.say(chat_id, "Done. Your book has been erased.")
        con = self.con(chat_id)
        try:
            if cmd == "/book": return self.say(chat_id, fmt_book(con))
            if cmd == "/debts":
                d = db.debts(con)
                return self.say(chat_id, "\n".join(f"{c}: {naira(n)}" for c, n in d.items()) or "Nobody owes you.")
            if cmd == "/stock":
                s = db.stock(con)
                return self.say(chat_id, "\n".join(fmt_stock_line(i, u).strip() for i, u in s.items()) or "No stock recorded yet.")
            if cmd == "/summary": return self.say(chat_id, fmt_summary(con))
            if cmd == "/remind": return self.say(chat_id, fmt_remind(con, " ".join(args)))
            if cmd == "/lowstock":
                if not (args and args[0].isdigit()):
                    return self.say(chat_id, "Say a number, for example /lowstock 5")
                db.set_setting(con, "low_stock", int(args[0]))
                return self.say(chat_id, f"Okay. I will warn you when an item is {int(args[0])} or fewer.")
            if cmd == "/daily":
                on = not (args and args[0].lower() == "off")
                db.set_setting(con, "daily", int(on))
                return self.say(chat_id, "Evening summary is on." if on else "Evening summary is off.")
            if cmd == "/undo":
                e = db.undo_last(con)
                return self.say(chat_id, f"Removed: {fmt_event(e)}" if e else "Nothing to undo.")
        finally:
            con.close()
        self.say(chat_id, "I do not know that command. Type /help.")

    def tick(self):
        """Send each active chat its summary once per day, after SUMMARY_HOUR Nigerian time."""
        import datetime as dt
        if (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).hour < self.summary_hour: return
        day = db.today_wat()
        for f in sorted(self.dir.glob("chat_*.db")) if self.dir.exists() else []:
            chat_id = int(f.stem.split("_")[1]); con = db.connect(str(f))
            try:
                if db.get_setting(con, "daily", "1") == "0" or db.get_setting(con, "last_summary") == day: continue
                if db.today(con)["entries"]:
                    self.say(chat_id, "Evening summary\n\n" + fmt_summary(con))
                db.set_setting(con, "last_summary", day)
            finally:
                con.close()

    def run(self, max_polls=None):
        print("Sola Telegram bot running. Voice notes:", "on" if self.transcriber else "off (set OPENAI_API_KEY)")
        polls = 0
        while not self.stop and (max_polls is None or polls < max_polls):
            polls += 1
            try:
                self.tick()
                for u in self.call("getUpdates", offset=self.offset, timeout=30):
                    self.offset = u["update_id"] + 1
                    try: self.handle(u)
                    except Exception as err: print("update failed:", type(err).__name__)
            except Exception as err:
                print("poll error:", type(err).__name__); time.sleep(5)

def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token: raise SystemExit("Set TELEGRAM_BOT_TOKEN (create a bot with @BotFather on Telegram).")
    allowed = {int(x) for x in os.environ.get("ALLOWED_CHAT_IDS", "").split(",") if x.strip()} or None
    Bot(token, os.environ.get("BOT_DATA_DIR", "data"), transcriber=transcribe.from_env(), allowed=allowed).run()

if __name__ == "__main__":
    main()

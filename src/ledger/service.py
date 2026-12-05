import os
from . import db, extract, rules

def handle(con, text: str) -> dict:
    """Extract events from text (LLM if a key is set, else offline rules) and record the valid ones."""
    source = "ai" if os.environ.get("ANTHROPIC_API_KEY") else "offline-rules"
    events = extract.extract(text) if source == "ai" else rules.parse(text)
    recorded, skipped = [], []
    for e in events:
        try:
            db.add_event(con, e); recorded.append(e)
        except (ValueError, KeyError, TypeError) as err:
            skipped.append({"event": e, "reason": str(err)})
    return {"source": source, "recorded": recorded, "skipped": skipped}


MAX_EVENTS = 500

def stateless(events: list, text: str) -> dict:
    """Replay a visitor's saved events in a throwaway in-memory ledger, then apply `text` (may be empty).
    Nothing is stored on the server, so each visitor's book stays in their own browser."""
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError("too many saved entries")
    con = db.connect(":memory:")
    for e in events:
        try:
            db.add_event(con, e)
        except (ValueError, KeyError, TypeError):
            pass  # ignore entries that no longer validate
    res = handle(con, text) if text else {"source": "none", "recorded": [], "skipped": []}
    rows = con.execute("SELECT kind,item,qty,customer,amount,on_credit FROM events ORDER BY id").fetchall()
    res["events"] = [dict(r, on_credit=bool(r["on_credit"])) for r in rows]
    res["state"] = db.state(con)
    con.close()
    return res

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

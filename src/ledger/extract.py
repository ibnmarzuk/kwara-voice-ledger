"""Turn a transcript (from a voice note) into validated ledger events using Claude."""
import json
import anthropic

MODEL = "claude-haiku-5-5"
SYSTEM = """You extract shop ledger events from a trader's message (English, Nigerian Pidgin or Yoruba, possibly transcribed imperfectly).
Return ONLY a JSON array. Each element: {"kind": "sale"|"payment"|"restock", "item": str|null, "qty": int|null,
"customer": str|null, "amount": int|null (whole naira, total for the line), "on_credit": bool}.
Rules: never guess numbers that were not said (use null); "owe/on credit/I go pay later" means on_credit true;
a customer paying back a debt is kind "payment". If the message holds no ledger event, return []."""

def extract(text: str, client=None) -> list[dict]:
    client = client or anthropic.Anthropic()
    msg = client.messages.create(model=MODEL, max_tokens=1024, system=SYSTEM,
                                 messages=[{"role": "user", "content": text}])
    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    events = json.loads(raw)
    if not isinstance(events, list):
        raise ValueError("model did not return a list")
    return events

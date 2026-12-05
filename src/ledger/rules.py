"""Offline fallback: parse simple English/Pidgin ledger sentences without an LLM.
Handles the common shapes only; the LLM extractor is the real path."""
import re

WORDS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
NUM = r"\d+|" + "|".join(WORDS)
CREDIT = r"\bon credit\b|\bon tick\b|\b(?:(?:he|she|they) )?(?:go |will )?pay later\b|\bowes?\b"
UNITS = r"(?:bags?|cartons?|packs?|tins?|crates?|bottles?|pieces?|units?|congos?|paints?)\s+(?:of\s+)?"

def _num(s):
    return int(s) if s.isdigit() else WORDS[s]

def _clause(c):
    c = c.strip().lower()
    if not c:
        return None
    amt = re.search(r"(?:\bfor\s+)?(?:₦|\bn(?=\d))(\d+)|\bfor\s+(\d+)(?:\s*naira)?|(\d+)\s*(?:naira|ngn)\b|(?:(?<=paid )|(?<=pay ))(\d+)", c)
    amount = int(next(g for g in amt.groups() if g)) if amt else None
    rest = (c[:amt.start()] + " " + c[amt.end():]) if amt else c
    credit = bool(re.search(CREDIT, rest))

    v = re.search(r"\b(sold|sell|sale of)\b", rest)
    kind = "sale"
    if not v:
        v = re.search(r"\b(bought|restocked?|buy|received)\b", rest)
        kind = "restock"
    pay = None if v else re.match(r"^(?P<c>.+?)\s+(?:paid|don pay|has paid|pay)\b", rest)
    if pay and amount is not None:
        return dict(kind="payment", item=None, qty=None, customer=pay["c"].strip().title(),
                    amount=amount, on_credit=False)

    if not v:
        return None
    s = rest[v.end():]
    customer = None
    cm = re.search(r"\bto\s+(.+?)(?=\s*(?:" + CREDIT + r")|,|$)", s)
    if cm:
        customer = cm[1].strip().title()
        s = s[:cm.start()] + " " + s[cm.end():]
    s = re.sub(CREDIT, " ", s).strip(" ,")
    qm = re.match(r"\s*(" + NUM + r")\b\s*", s)
    qty = _num(qm[1]) if qm else None
    if qm:
        s = s[qm.end():]
    s = re.sub(r"^" + UNITS, "", s.strip()).strip(" ,")
    if not s:
        return None
    return dict(kind=kind, item=s, qty=qty, customer=customer, amount=amount, on_credit=credit)

def parse(text: str) -> list[dict]:
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    parts = re.split(r"[.;\n]| and (?=sold|bought|restock|sell|\w+ (?:paid|don pay))", text.lower())
    return [e for e in (_clause(p) for p in parts) if e]

"""Offline fallback: parse simple English/Pidgin ledger sentences without an LLM.
Handles the common shapes only; the LLM extractor is the real path."""
import re

WORDS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
NUM = r"\d+|" + "|".join(WORDS)
CREDIT = r"\bon credit\b|\bon tick\b|\b(?:(?:he|she|they) )?(?:go |will )?pay later\b|\bowes?\b"
UNITS = r"(?:bags?|cartons?|packs?|tins?|crates?|bottles?|pieces?|units?|congos?|paints?)\s+(?:of\s+)?"

_U = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_T = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_NW = "|".join(sorted([*_U, *_T, "hundred", "thousand", "million"], key=len, reverse=True))
_SEQ = re.compile(rf"\b(?:{_NW})(?:[\s-]+(?:and\s+)?(?:{_NW}))*\b")

def _seq_value(m):
    total = cur = 0
    for w in re.split(r"[\s-]+", m.group(0)):
        if w == "and": continue
        if w in _U: cur += _U[w]
        elif w in _T: cur += _T[w]
        elif w == "hundred": cur = max(cur, 1) * 100
        else: total += max(cur, 1) * (1000 if w == "thousand" else 10**6); cur = 0
    return str(total + cur)

def normalise(text: str) -> str:
    """'thirty thousand' -> 30000, '30k' -> 30000, '30,000' -> 30000."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text.lower())
    text = re.sub(r"(\d+(?:\.\d+)?)\s?k\b", lambda m: str(round(float(m[1]) * 1000)), text)
    return _SEQ.sub(_seq_value, text)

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
    pay = None if v else re.match(r"^(?P<c>.+?)\s+(?:paid|don pay|has paid|pay|settled|cleared|returned|brought|gave me)\b", rest)
    if pay and amount is None:
        nums = re.findall(r"\d+", rest[pay.end():])
        amount = int(nums[-1]) if nums else None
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
    if amount is None:  # a bare number left after the quantity is the amount, e.g. "sold 3 crates of egg to Ade, 4500"
        bare = re.search(r"\b(\d+)\b", s)
        if bare:
            amount = int(bare[1]); s = (s[:bare.start()] + " " + s[bare.end():]).strip(" ,")
    s = re.sub(r"\s+", " ", s).strip(" ,")
    if not s:
        return None
    return dict(kind=kind, item=s, qty=qty, customer=customer, amount=amount, on_credit=credit)

def parse(text: str) -> list[dict]:
    text = normalise(text)
    parts = re.split(r"(?<!\d)[.;\n]|[.;\n](?!\d)| and (?=sold|bought|restock|sell|\w+ (?:paid|don pay))", text)
    return [e for e in (_clause(p) for p in parts) if e]

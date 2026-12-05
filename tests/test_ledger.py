import json, pytest
from ledger import db, extract

def con(): return db.connect()

def test_credit_sale_then_part_payment():
    c = con()
    db.add_event(c, dict(kind="sale", item="Rice", qty=2, customer="mama tunde", amount=30000, on_credit=True))
    db.add_event(c, dict(kind="payment", customer="Mama Tunde", amount=10000))
    assert db.debts(c) == {"Mama Tunde": 20000}

def test_cash_sale_creates_no_debt():
    c = con()
    db.add_event(c, dict(kind="sale", item="rice", qty=1, amount=15000))
    assert db.debts(c) == {}

def test_stock_levels():
    c = con()
    db.add_event(c, dict(kind="restock", item="rice", qty=10, amount=0))
    db.add_event(c, dict(kind="sale", item="rice", qty=3, amount=45000))
    assert db.stock(c) == {"rice": 7}

@pytest.mark.parametrize("bad", [
    dict(kind="refund", item="x"), dict(kind="sale", item="x", amount=-5),
    dict(kind="sale", item="x", qty=0), dict(kind="sale", amount=5),
    dict(kind="payment", amount=5), dict(kind="sale", item="x", on_credit=True),
    dict(kind="sale", item="x", amount=1.5)])
def test_rejects_bad_events(bad):
    with pytest.raises(ValueError):
        db.add_event(con(), bad)

class Fake:
    def __init__(self, text):
        self.messages = self; self.text = text
    def create(self, **kw):
        class B: pass
        b = B(); b.text = self.text
        class M: content = [b]
        return M

def test_extract_parses_fenced_json():
    ev = [dict(kind="sale", item="rice", qty=2, customer="Mama Tunde", amount=30000, on_credit=True)]
    assert extract.extract("x", Fake("```json\n" + json.dumps(ev) + "\n```")) == ev

def test_extract_rejects_non_list():
    with pytest.raises(ValueError):
        extract.extract("x", Fake('{"kind":"sale"}'))

from ledger import rules, service

def test_rules_credit_sale_with_comma_amount():
    assert rules.parse("Sold 2 bags of rice to Mama Tunde on credit, 30,000 naira") == [
        dict(kind="sale", item="rice", qty=2, customer="Mama Tunde", amount=30000, on_credit=True)]

def test_rules_payment_and_pidgin_credit():
    assert rules.parse("Mama Tunde paid 10000")[0]["kind"] == "payment"
    e = rules.parse("sold 1 bag of beans to Baba Sule, he go pay later, 28000 naira")[0]
    assert e["on_credit"] and e["customer"] == "Baba Sule" and e["item"] == "beans"

def test_rules_ignores_chatter():
    assert rules.parse("hello how far") == []

def test_service_skips_invalid_without_crashing(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = con()
    r = service.handle(c, "sold 2 bags of rice on credit, 30000 naira")  # credit but no customer
    assert r["recorded"] == [] and len(r["skipped"]) == 1

def test_stateless_replays_events_and_applies_new_text(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r1 = service.stateless([], "sold 2 bags of rice to Mama Tunde on credit, 30000 naira")
    r2 = service.stateless(r1["events"], "Mama Tunde paid 10000")
    assert r2["state"]["debts"] == {"Mama Tunde": 20000} and len(r2["events"]) == 2
    assert service.stateless(r2["events"], "")["state"] == r2["state"]   # empty text = just state

def test_stateless_rejects_oversized_and_ignores_garbage(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ValueError):
        service.stateless([{}] * 501, "")
    assert service.stateless([{"kind": "evil"}, "x", 5], "")["events"] == []

@pytest.mark.parametrize("text,expect", [
    ("Sold two bags of rice to Mama Tunde on credit, thirty thousand naira", dict(qty=2, amount=30000, customer="Mama Tunde", on_credit=True, item="rice")),
    ("sold 2 bags of rice to Ade on credit 30k", dict(qty=2, amount=30000, item="rice")),
    ("sold 3 crates of egg to Ade, 4500", dict(qty=3, amount=4500, item="egg", customer="Ade")),
    ("bought twenty cartons of indomie for forty five thousand", dict(kind="restock", qty=20, amount=45000, item="indomie")),
    ("sold one bag of beans for one hundred and fifty thousand naira", dict(qty=1, amount=150000, item="beans")),
    ("Mama Tunde settled 5k", dict(kind="payment", amount=5000, customer="Mama Tunde")),
    ("Baba Sule brought 12,500", dict(kind="payment", amount=12500, customer="Baba Sule")),
])
def test_rules_spoken_and_shorthand_amounts(text, expect):
    got = rules.parse(text)
    assert len(got) == 1 and expect.items() <= got[0].items(), got

def test_rules_does_not_split_decimals_or_misread_quantity_as_amount():
    assert rules.parse("sold 2 bags of rice to Ade")[0]["amount"] is None
    assert rules.parse("sold 1 bag of rice for 2.5k")[0]["amount"] == 2500

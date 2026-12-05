import pytest
from ledger.telegram_bot import Bot

@pytest.fixture
def bot(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sent = []
    def call(method, **p):
        if method == "sendMessage": sent.append((p["chat_id"], p["text"]))
        if method == "getFile": return {"file_path": "voice/1.ogg"}
    b = Bot(data_dir=tmp_path, call=call, fetch=lambda p: b"OGG")
    b.sent = sent
    return b

def msg(chat, **kw): return {"update_id": 1, "message": {"chat": {"id": chat}, **kw}}

def test_sale_debt_undo_flow(bot):
    bot.handle(msg(1, text="Sold 2 bags of rice to Mama Tunde on credit, 30,000 naira"))
    assert "Recorded" in bot.sent[-1][1] and "Mama Tunde" in bot.sent[-1][1]
    bot.handle(msg(1, text="/debts")); assert "₦30,000" in bot.sent[-1][1]
    bot.handle(msg(1, text="/undo")); assert bot.sent[-1][1].startswith("Removed")
    bot.handle(msg(1, text="/debts")); assert "Nobody" in bot.sent[-1][1]

def test_each_chat_has_its_own_book(bot):
    bot.handle(msg(1, text="Sold 1 bag of rice to Ade on credit, 15000 naira"))
    bot.handle(msg(2, text="/debts")); assert "Nobody" in bot.sent[-1][1]

def test_delete_my_data(bot):
    bot.handle(msg(1, text="bought 5 cartons of milk for 10000"))
    assert bot.path(1).exists()
    bot.handle(msg(1, text="/delete_my_data")); assert not bot.path(1).exists()

def test_voice_without_stt_is_honest(bot):
    bot.handle(msg(1, voice={"file_id": "x"})); assert "not switched on" in bot.sent[-1][1]

def test_voice_with_stt_transcribes_then_records(bot):
    bot.transcriber = lambda audio: "Mama Tunde paid 5000" if audio == b"OGG" else ""
    bot.handle(msg(1, voice={"file_id": "x"}))
    assert "I heard" in bot.sent[0][1] and "Payment ₦5,000" in bot.sent[1][1]

def test_chatter_and_unknown_command(bot):
    bot.handle(msg(1, text="how far")); assert "did not find" in bot.sent[-1][1]
    bot.handle(msg(1, text="/nope")); assert "do not know" in bot.sent[-1][1]

def test_allowlist_ignores_strangers(bot):
    bot.allowed = {1}
    bot.handle(msg(9, text="/help")); assert bot.sent == []

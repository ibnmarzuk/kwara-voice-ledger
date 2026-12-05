# Sola: a voice-note shop ledger for market traders

Kwara AI Summit 2.0 hackathon project (Build track, 18-19 Dec 2026, Ilorin Innovation Hub).

A trader sends a voice note ("sold two bags of rice to Mama Tunde on credit").
The agent turns it into ledger entries, tracks who owes what, and reports stock and debts.

## Status
Working web demo: chat + mic (browser speech recognition) -> ledger -> live debts, stock and totals. Without `ANTHROPIC_API_KEY` it uses an offline rule parser (simple English/Pidgin sentences only); with a key it uses Claude. Not yet built: reliable Yoruba speech-to-text, Telegram bot, daily summary and low-stock alerts.

## Quick start
```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
export ANTHROPIC_API_KEY=...   # only needed for extraction
python -m ledger "sold 2 bags of rice to Mama Tunde on credit, 30000 naira"
python -m ledger --report
python -m ledger.server          # web demo at http://127.0.0.1:8000
```

## Layout
- `src/ledger/db.py`: SQLite ledger (sales, payments, restocks, balances, stock)
- `src/ledger/rules.py`: offline fallback parser
- `src/ledger/server.py`, `web/`: stdlib server and the front end
- `src/ledger/extract.py`: LLM turns a transcript into validated events
- `docs/agent-log.md`: how I worked with the AI agent (judging evidence; keep it updated)
- `docs/validation.md`: notes from talking to real traders

## Plan
1. Talk to 3-4 traders at Oja Oba (before 11 Dec). Record what they do today.
2. Test Yoruba/Pidgin speech-to-text on real accents and noise. Fall back to Pidgin/English if poor.
3. Telegram bot (WhatsApp Business API approval is too slow for two days).
4. Daily summary and low-stock alerts.

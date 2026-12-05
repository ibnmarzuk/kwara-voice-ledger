# Sola: a voice-note shop ledger for market traders

A trader sends a voice note ("sold two bags of rice to Mama Tunde on credit").
The agent turns it into ledger entries, tracks who owes what, and reports stock and debts.

## Status
Working web demo: chat + mic (browser speech recognition) -> ledger -> live debts, stock and totals. Without `ANTHROPIC_API_KEY` it uses an offline rule parser (simple English/Pidgin sentences only); with a key it uses Claude. Telegram bot (with summaries, low-stock warnings and debt reminders) is tested over real HTTP against a fake Telegram server; it has not yet run against the real Telegram. Not yet built: reliable Yoruba speech-to-text, an always-on host.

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

## Telegram bot
1. In Telegram, message **@BotFather**, send `/newbot`, copy the token.
2. Run:
```bash
export TELEGRAM_BOT_TOKEN=...      # required
export ANTHROPIC_API_KEY=...       # recommended: AI reader
export OPENAI_API_KEY=...          # optional: voice notes via Whisper
export STT_LANGUAGE=yo             # optional language hint
python -m ledger.telegram_bot
```
Each chat gets its own private ledger in `data/` (never committed). Commands: `/book /debts /stock /summary /lowstock N /remind NAME /daily on|off /undo /delete_my_data`.
An evening summary is sent once a day after `SUMMARY_HOUR` (Nigerian time, default 20) to chats that had activity that day.
Without `OPENAI_API_KEY` the bot asks people to type; voice notes need a speech-to-text provider.

## Layout
- `src/ledger/telegram_bot.py`, `transcribe.py`: Telegram front end and voice-note transcription
- `src/ledger/db.py`: SQLite ledger (sales, payments, restocks, balances, stock)
- `src/ledger/rules.py`: offline fallback parser
- `src/ledger/server.py`, `public/`, `api/message.py`: local server, front end and the stateless Vercel function (each visitor's book is stored in their own browser)
- `src/ledger/extract.py`: LLM turns a transcript into validated events
- `docs/agent-log.md`: how I worked with the AI agent (keep it updated)
- `docs/validation.md`: notes from talking to real traders

## Plan
1. Talk to 3-4 traders at Oja Oba (this week). Record what they do today.
2. Test Yoruba/Pidgin speech-to-text on real accents and noise. Fall back to Pidgin/English if poor.
3. ~~Telegram bot~~ done (WhatsApp Business API approval is too slow).
4. Daily summary and low-stock alerts.

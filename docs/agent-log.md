# Agent working log
How I worked with the AI agent. One entry per session.

## 2026-12-05: project set up
- Asked: research problems worth solving, then scaffold the repo.
- Agent: researched four areas, proposed three ideas, I picked the voice-note ledger. Scaffolded ledger core and tests.
- Verified: unit tests pass. Extraction not yet tried against a live model.

## 2026-12-05: web UI
- Asked: build the front end; the reference screenshot (a freelance-payments landing page) was inspiration only, so the design is original (warm paper, indigo and sun-yellow, serif display type).
- Agent: wrote the offline rule parser, stdlib JSON server and static front end. The chat panel is the real demo and the ledger cards update live.
- Verified: unit tests, API calls with curl, Playwright screenshots on desktop and mobile with no console errors. Fixed parser bugs found by running sentences (bare-number payments, "for N6000" leaving "for" in the item, "go pay later" mis-read as a payment).
- Not verified: live AI extraction (no key here), browser mic on a real phone, Yoruba recognition.

## 2026-12-05: Telegram bot, public-repo cleanup
- Asked: switch the front end to a Telegram bot; remove event and competition references because the repo is public.
- Agent: wrote the bot (stdlib long polling, one private ledger per chat, /undo, /delete_my_data, optional Whisper transcription), scrubbed wording, ignored `data/`.
- Verified: 23 tests, with Telegram and speech APIs replaced by fakes.
- Not verified: real Telegram round trip (no bot token here), voice-note transcription, Yoruba accuracy.

## 2026-12-05: summaries, reminders, loop test
- Asked: keep building while I validate with traders.
- Agent: added /summary, /lowstock, /remind (English + Pidgin text to copy), /daily, a once-a-day evening summary (Nigerian time), and a configurable Telegram base URL so the real polling loop can be tested.
- Verified: 30 tests, including the polling loop over real HTTP against a local fake Telegram (offset advances, reply sent).
- Not verified: real Telegram, summary timing in production, whether traders want any of this.

## 2026-12-05: Vercel demo, parser and wording polish
- Asked: deploy a preview, then keep building.
- Agent: made the web demo stateless (ledger in the visitor's browser) and deployed it to Vercel from GitHub; taught the parser spoken amounts ("thirty thousand"), "30k", bare trailing amounts and more payment verbs; fixed "1 sales", negative stock wording and the long /start help (rest moved to /more).
- Verified: 42 tests; local browser run (persistence across reload, separate visitors, clear); live page returns 200 on Vercel.
- Not verified: POST to the deployed function from a real browser, real Telegram, voice, Yoruba.

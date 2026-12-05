# Agent working log
Judges want to see how I worked with the agent. One entry per session.

## 2026-12-05: project set up
- Asked: research ideas for the hackathon, then scaffold the repo.
- Agent: researched four areas, proposed three ideas, I picked the voice-note ledger. Scaffolded ledger core and tests.
- Verified: unit tests pass. Extraction not yet tried against a live model.

## 2026-12-05: web UI
- Asked: build the front end; the reference screenshot (a freelance-payments landing page) was inspiration only, so the design is original (warm paper, indigo and sun-yellow, serif display type).
- Agent: wrote the offline rule parser, stdlib JSON server and static front end. The chat panel is the real demo and the ledger cards update live.
- Verified: unit tests, API calls with curl, Playwright screenshots on desktop and mobile with no console errors. Fixed parser bugs found by running sentences (bare-number payments, "for N6000" leaving "for" in the item, "go pay later" mis-read as a payment).
- Not verified: live AI extraction (no key here), browser mic on a real phone, Yoruba recognition.

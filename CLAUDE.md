# Project notes for the agent
- Python 3.11+, SQLite, no heavy frameworks. Keep it demoable in two minutes.
- Money is stored as integer naira (kobo not needed). Never use floats for money.
- Extraction output must be validated before it touches the database; reject unknown event types.
- After each work session, append what was asked, what the agent did, and what was verified to docs/agent-log.md.

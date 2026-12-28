# Support Desk

A web app for technical support teams. A customer's ticket comes in with a log or a browser network recording (HAR file). The app finds the errors, suggests a likely cause, sets the severity and escalates what engineering has to fix.

Built with Python, Flask, SQLite, LangChain and the Claude API.

## What it does

- **Log analysis:** groups repeated errors and counts them.
- **Network inspection:** reads a HAR file and lists failed and slow requests.
- **AI triage:** LangChain sends the ticket and evidence to Claude and gets back a checked, structured result: category, severity, likely cause, next steps and a reply draft.
- **Escalation rules:** security issues, data loss and server errors are always escalated. The AI can add an escalation but not remove one.
- **Works without AI:** if there is no API key, or the AI call fails, simple rules triage the ticket.
- **Privacy:** passwords, tokens, email addresses and card-like numbers are hidden before anything goes to the AI. HAR cookies and headers are never stored.
- **Root cause:** a ticket cannot be resolved until its root cause is written down.
- **Request IDs:** an error page shows an ID that can be found in `logs/app.log`.

## Run (Windows)

    python -m venv .venv
    .venv\Scripts\pip install -r requirements.txt
    .venv\Scripts\python app.py

Open http://127.0.0.1:5000. To try it, create a ticket with the files in `samples/`.

For AI triage, set `ANTHROPIC_API_KEY` before starting. Each ticket is then one paid API call. The model is `claude-opus-5-6`, which needs 30-day data retention; set `SUPPORT_DESK_MODEL` to use another one.

## Test

    .venv\Scripts\python -m pytest

The tests use a local stand-in for the Claude API, so they cost nothing.

## Code

| File | Job |
|---|---|
| `support_desk/__init__.py` | Pages, JSON API and request logging |
| `support_desk/evidence.py` | Log and HAR analysis, hiding secrets |
| `support_desk/triage.py` | LangChain pipeline, fallback rules, escalation |
| `support_desk/store.py` | SQLite storage and status changes |

`GET /api/tickets` and `GET /api/tickets/<id>` return the same data as JSON.

## Limits

There is no login, so the server accepts connections only from this computer. Hiding secrets uses patterns and can miss unusual ones.

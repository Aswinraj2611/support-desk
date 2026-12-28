# Support Desk

[![Tests](https://github.com/Aswinraj2611/support-desk/actions/workflows/tests.yml/badge.svg)](https://github.com/Aswinraj2611/support-desk/actions/workflows/tests.yml)

A web app for technical support teams. A customer's ticket comes in with a log or a browser network recording (HAR file). The app finds the errors, suggests a likely cause, sets the severity and escalates what engineering has to fix.

Built with Python, Flask, SQLite, LangChain and the Claude API.

![The ticket list, sorted by reply time](docs/tickets.jpg)

## What it does

- **Teams:** a software-as-a-service (SaaS) design. Each team signs up, invites members and sees only its own tickets.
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

Open http://127.0.0.1:5000 and create an account. To try it, create a ticket with the files in `samples/`.

For AI triage, set `ANTHROPIC_API_KEY` before starting. Each ticket is then one paid API call. The model is `claude-opus-5-6`, which needs 30-day data retention; set `SUPPORT_DESK_MODEL` to use another one.

## How good is the triage?

Measured without AI on tickets that were not used to improve the rules:

| Tickets | First rules | Current rules |
|---|---|---|
| 108 from the public [Bitext dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) | 67% | 96% |
| 30 sample tickets written for this project | 57% | 60% |

- Keyword rules do well on common requests and poorly on problems described in free words. In the sample tickets they noticed only 1 of 5 security problems.
- Because of this, a ticket that matches no rule is marked for a person to read at once. This was added after the measurement.
- The AI triage has not been measured yet. `python evaluation/evaluate.py --ai` does it, with one paid API call for each ticket.

[RESULTS.md](evaluation/RESULTS.md) has the numbers for each category. The sample tickets are made up, by the same author as the rules.

## Put it online

The `Dockerfile` runs the app on port 8000 and keeps its data in `/data`, which needs a permanent disk. Run one copy only, because it uses SQLite.

| Setting | Meaning |
|---|---|
| `SECRET_KEY` | A long random text that signs login cookies |
| `BEHIND_HTTPS_PROXY=1` | Set this when the host adds HTTPS in front of the app |
| `ANTHROPIC_API_KEY` | Optional, turns on AI triage |
| `SUPPORT_DESK_AI_LIMIT` | AI tickets per team in 24 hours, 50 if not set |

Anyone can sign up, so set a spending limit on the API key as well.

## Test

    .venv\Scripts\python -m pytest

The tests use a local stand-in for the Claude API, so they cost nothing. GitHub runs them on every push and also starts the Docker image.

## Code

| File | Job |
|---|---|
| `support_desk/__init__.py` | Pages, JSON API and request logging |
| `support_desk/accounts.py` | Sign-up, login and blocking repeated wrong passwords |
| `support_desk/evidence.py` | Log and HAR analysis, hiding secrets |
| `support_desk/triage.py` | LangChain pipeline, fallback rules, escalation |
| `support_desk/store.py` | SQLite storage and status changes |

`GET /api/tickets` and `GET /api/tickets/<id>` return the same data as JSON to a logged-in user.

## Data

`evaluation/bitext_tickets.json` is a sample of 216 tickets from the Bitext dataset, changed to this app's categories, under the [Community Data License Agreement, Sharing 1.0](evaluation/BITEXT-LICENSE.txt). `evaluation/sample_tickets.json` was written for this project.

## Limits

There is no password reset, and email addresses are not verified. Hiding secrets uses patterns and can miss unusual ones.

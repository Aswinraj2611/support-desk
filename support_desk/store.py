"""SQLite storage for teams, users, tickets and their history."""

import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS teams (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    invite_code TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    team_id INTEGER NOT NULL REFERENCES teams(id),
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    team_id INTEGER NOT NULL REFERENCES teams(id),
    customer TEXT NOT NULL,
    subject TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL,
    severity TEXT NOT NULL,
    category TEXT NOT NULL,
    evidence TEXT NOT NULL,
    triage TEXT NOT NULL,
    root_cause TEXT,
    created_at TEXT NOT NULL,
    due_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    at TEXT NOT NULL,
    text TEXT NOT NULL
);
"""

# Hours until the team should have answered.
TARGET_HOURS = {"critical": 1, "high": 4, "medium": 24, "low": 72}

# Which status can follow which.
MOVES = {
    "open": ["waiting", "escalated", "resolved"],
    "escalated": ["waiting", "open", "resolved"],
    "waiting": ["open", "escalated", "resolved"],
    "resolved": ["open"],
}


class Store:
    def __init__(self, path):
        self.path = path
        with self._db() as db:
            db.executescript(SCHEMA)

    def _db(self):
        db = sqlite3.connect(self.path, factory=_ClosingConnection)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def add_user(self, email, password_hash, team_name, invite_code):
        with self._db() as db:
            if invite_code:
                team = db.execute("SELECT id FROM teams WHERE invite_code = ?", [invite_code]).fetchone()
                if team is None:
                    raise ValueError("This invite code is not valid.")
                team_id = team["id"]
            else:
                team_id = db.execute("INSERT INTO teams (name, invite_code) VALUES (?, ?)",
                                     [team_name, secrets.token_urlsafe(12)]).lastrowid
            return db.execute("INSERT INTO users (team_id, email, password_hash) VALUES (?, ?, ?)",
                              [team_id, email, password_hash]).lastrowid

    def user_by_email(self, email):
        with self._db() as db:
            return db.execute("SELECT id, password_hash FROM users WHERE email = ?", [email]).fetchone()

    def user(self, user_id):
        with self._db() as db:
            return db.execute(
                "SELECT users.email, users.team_id, teams.name AS team, teams.invite_code"
                " FROM users JOIN teams ON teams.id = users.team_id WHERE users.id = ?", [user_id]).fetchone()

    def members(self, team_id):
        with self._db() as db:
            return [row["email"] for row in db.execute("SELECT email FROM users WHERE team_id = ? ORDER BY id", [team_id])]

    def ai_tickets_last_day(self, team_id):
        """How many tickets the AI triaged for this team in the last 24 hours."""
        since = (_now() - timedelta(days=1)).isoformat()
        with self._db() as db:
            return db.execute(
                "SELECT count(*) FROM tickets WHERE team_id = ? AND created_at > ?"
                " AND json_extract(triage, '$.source') = 'ai'", [team_id, since]).fetchone()[0]

    # Every ticket query below also checks the team, so one team can never reach another team's tickets.

    def add(self, team_id, customer, subject, description, evidence, triage):
        now = _now()
        reasons = triage["escalation_reasons"]
        status = "escalated" if reasons else "open"
        due = now + timedelta(hours=TARGET_HOURS[triage["severity"]])
        with self._db() as db:
            ticket_id = db.execute(
                "INSERT INTO tickets (team_id, customer, subject, description, status, severity, category, evidence, triage,"
                " created_at, due_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (team_id, customer, subject, description, status, triage["severity"], triage["category"],
                 json.dumps(evidence), json.dumps(triage), now.isoformat(), due.isoformat()),
            ).lastrowid
            _event(db, ticket_id, f"Ticket received and triaged by {'AI' if triage['source'] == 'ai' else 'rules'}")
            if reasons:
                _event(db, ticket_id, "Escalated to engineering: " + "; ".join(reasons))
        return ticket_id

    def list(self, team_id):
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM tickets WHERE team_id = ? ORDER BY status = 'resolved', due_at", [team_id]).fetchall()
        return [_ticket(row) for row in rows]

    def get(self, team_id, ticket_id):
        with self._db() as db:
            row = db.execute("SELECT * FROM tickets WHERE id = ? AND team_id = ?", [ticket_id, team_id]).fetchone()
            if row is None:
                return None
            events = db.execute("SELECT at, text FROM events WHERE ticket_id = ? ORDER BY id", [ticket_id]).fetchall()
        return {**_ticket(row), "events": [dict(e) for e in events]}

    def move(self, team_id, user, ticket_id, status, note):
        """Change the status. A ticket can only be resolved with its root cause written down."""
        with self._db() as db:
            row = db.execute("SELECT status FROM tickets WHERE id = ? AND team_id = ?", [ticket_id, team_id]).fetchone()
            if row is None:
                raise LookupError(ticket_id)
            if status not in MOVES[row["status"]]:
                raise ValueError(f"A ticket cannot go from {row['status']} to {status or 'nothing'}.")
            if status == "resolved" and not note:
                raise ValueError("Write the root cause before resolving the ticket.")
            db.execute("UPDATE tickets SET status = ? WHERE id = ?", [status, ticket_id])
            if status == "resolved":
                db.execute("UPDATE tickets SET root_cause = ? WHERE id = ?", [note, ticket_id])
            _event(db, ticket_id, f"{user}: {row['status']} → {status}" + (f". {note}" if note else ""))


class _ClosingConnection(sqlite3.Connection):
    """`with` on a normal connection commits but leaves the file open."""

    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _event(db, ticket_id, text):
    db.execute("INSERT INTO events (ticket_id, at, text) VALUES (?, ?, ?)", [ticket_id, _now().isoformat(), text])


def _ticket(row):
    ticket = dict(row)
    ticket["evidence"] = json.loads(ticket["evidence"])
    ticket["triage"] = json.loads(ticket["triage"])
    ticket["overdue"] = ticket["status"] != "resolved" and datetime.fromisoformat(ticket["due_at"]) < _now()
    return ticket

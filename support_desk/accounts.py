"""Sign-up, login and teams. Each team sees only its own tickets."""

import re
import secrets
import sqlite3
import time

from werkzeug.security import check_password_hash, generate_password_hash

MAX_TRIES = 5
LOCK_SECONDS = 15 * 60
# Checked when the email is unknown, so both cases take the same time.
NO_USER_HASH = generate_password_hash(secrets.token_hex())


class LoginLimit:
    """Blocks an email and address pair after too many wrong passwords. Kept in memory, for one server process."""

    def __init__(self):
        self.failed = {}

    def blocked(self, key):
        recent = [t for t in self.failed.get(key, []) if time.monotonic() - t < LOCK_SECONDS]
        if recent:
            self.failed[key] = recent
        else:
            self.failed.pop(key, None)
        return len(recent) >= MAX_TRIES

    def fail(self, key):
        self.failed.setdefault(key, []).append(time.monotonic())

    def clear(self, key):
        self.failed.pop(key, None)


def sign_up(store, email, password, team_name, invite_code):
    """Create a new team, or join one with its invite code. Returns the user ID."""
    email = email.strip().lower()
    team_name, invite_code = team_name.strip(), invite_code.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 254:
        raise ValueError("Please enter a valid email address.")
    if not 10 <= len(password) <= 200:
        raise ValueError("The password needs 10 to 200 characters.")
    if not invite_code and not 1 <= len(team_name) <= 80:
        raise ValueError("Enter a name for a new team (at most 80 characters) or an invite code.")
    try:
        return store.add_user(email, generate_password_hash(password), team_name, invite_code)
    except sqlite3.IntegrityError as error:
        raise ValueError("This email address already has an account.") from error


def log_in(store, email, password):
    """Return the user ID, or None if the email or password is wrong."""
    user = store.user_by_email(email.strip().lower())
    correct = check_password_hash(user["password_hash"] if user else NO_USER_HASH, password)
    return user["id"] if user and correct else None

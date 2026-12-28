import re

import pytest

import support_desk
from support_desk import create_app
from support_desk.triage import triage_with_rules

from .conftest import sign_up
from .test_app import add


def log_in(client, password):
    return client.post("/login", data={"email": "asha@example.com", "password": password})


def test_login_is_needed(app):
    visitor = app.test_client()
    assert visitor.get("/").location == "/login"
    assert visitor.post("/tickets").location == "/login"
    assert visitor.get("/api/tickets").status_code == 401
    assert visitor.get("/health").json == {"status": "ok"}


def test_a_team_cannot_reach_another_teams_tickets(app, client):
    add(client)
    other = app.test_client()
    sign_up(other, "bala@example.com", team="Team B")
    assert other.get("/api/tickets").json == []
    assert other.get("/tickets/1").status_code == 404
    assert other.get("/api/tickets/1").status_code == 404
    assert other.post("/tickets/1/status", data={"status": "waiting"}).status_code == 404
    assert client.get("/api/tickets/1").json["status"] == "open"


def test_invite_code_joins_the_same_team(app, client):
    add(client)
    code = re.search(r"<code>(.+?)</code>", client.get("/team").text)[1]
    mate = app.test_client()
    assert sign_up(mate, "bala@example.com", invite=code).location == "/"
    mate.post("/tickets/1/status", data={"status": "waiting"})
    assert "bala@example.com: open" in client.get("/api/tickets/1").json["events"][-1]["text"]


@pytest.mark.parametrize("email, changes", [
    ("asha@example.com", {"team": "X"}), ("ASHA@example.com ", {"team": "X"}), ("no-at-sign", {"team": "X"}),
    ("new@example.com", {"team": "X", "password": "short"}), ("new@example.com", {}), ("new@example.com", {"invite": "wrong"}),
])
def test_bad_sign_up_is_refused(app, client, email, changes):
    visitor = app.test_client()
    assert sign_up(visitor, email, **changes).status_code == 400
    assert visitor.get("/").location == "/login"


def test_log_out_and_in(client):
    client.post("/logout")
    assert client.get("/").location == "/login"
    assert log_in(client, "wrong password").status_code == 401
    assert log_in(client, "long enough 1").location == "/"


def test_too_many_wrong_passwords_are_blocked(client):
    client.post("/logout")
    for _ in range(5):
        assert log_in(client, "wrong password").status_code == 401
    assert log_in(client, "long enough 1").status_code == 429


def test_restart_keeps_the_login(tmp_path, client):
    cookie = client.get_cookie("session").value
    again = create_app(tmp_path).test_client()
    again.set_cookie("session", cookie)
    assert again.get("/").status_code == 200


def test_ai_is_used_up_to_the_daily_limit(tmp_path, monkeypatch):
    used = []

    def fake(subject, description, evidence, use_ai):
        used.append(use_ai)
        return {**triage_with_rules(subject, description, evidence).model_dump(),
                "source": "ai" if use_ai else "rules", "escalation_reasons": []}

    monkeypatch.setenv("SUPPORT_DESK_AI_LIMIT", "2")
    monkeypatch.setattr(support_desk, "run_triage", fake)
    client = create_app(tmp_path).test_client()
    sign_up(client, "asha@example.com", team="Team A")
    for _ in range(3):
        add(client)
    assert used == [True, True, False]

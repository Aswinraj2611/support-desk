import pytest

from support_desk import create_app


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "SECRET_KEY", "BEHIND_HTTPS_PROXY", "SUPPORT_DESK_AI_LIMIT"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path)


@pytest.fixture
def client(app):
    """A browser that is logged in as a member of its own team."""
    client = app.test_client()
    sign_up(client, "asha@example.com", team="Team A")
    return client


def sign_up(client, email, **changes):
    return client.post("/signup", data={"email": email, "password": "long enough 1", **changes})

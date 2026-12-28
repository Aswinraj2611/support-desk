import pytest

from support_desk import create_app


@pytest.fixture(autouse=True)
def no_real_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path / "test.db", tmp_path / "logs").test_client()

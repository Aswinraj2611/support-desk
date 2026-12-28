from pathlib import Path

import pytest

from support_desk.evidence import analyse_har, analyse_log, redact

SAMPLES = Path(__file__).parent.parent / "samples"


def test_same_error_is_grouped_and_counted():
    result = analyse_log((SAMPLES / "checkout.log").read_text())
    assert (result["errors"], result["warnings"]) == (3, 1)
    assert result["groups"][0]["count"] == 3
    assert "TimeoutError" in result["groups"][0]["example"]


def test_har_shows_failed_and_slow_requests_without_the_query():
    result = analyse_har((SAMPLES / "checkout.har").read_text())
    assert result["total"] == 3
    assert [r["status"] for r in result["failed"]] == [502, 404]
    assert result["slow"][0]["url"] == "https://shop.example.com/api/pay"


@pytest.mark.parametrize("bad", ["", "hello", "[]", '{"log": {}}', '{"log": {"entries": [1]}}'])
def test_bad_har_is_refused(bad):
    with pytest.raises(ValueError, match="not a valid HAR"):
        analyse_har(bad)


def test_secrets_are_hidden():
    text = redact("password=hunter2 Authorization: Bearer abc.def ravi@example.com 4111 1111 1111 1111")
    for secret in ("hunter2", "abc.def", "ravi@", "4111"):
        assert secret not in text

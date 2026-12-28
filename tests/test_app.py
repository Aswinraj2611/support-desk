import io
from pathlib import Path

import support_desk

SAMPLES = Path(__file__).parent.parent / "samples"


def add(client, **changes):
    data = {"customer": "Ravi", "subject": "How do I export?", "description": "I need a CSV file.", **changes}
    return client.post("/tickets", data=data, content_type="multipart/form-data")


def test_ticket_with_evidence_is_escalated(client):
    har = (io.BytesIO((SAMPLES / "checkout.har").read_bytes()), "checkout.har")
    response = add(client, subject="Checkout fails", log=(SAMPLES / "checkout.log").read_text(), har=har)
    assert response.status_code == 302
    ticket = client.get("/api/tickets/1").json
    assert ticket["status"] == "escalated"
    assert ticket["evidence"]["log"]["errors"] == 3
    page = client.get("/tickets/1").text
    assert "502" in page and "abc123" not in page


def test_missing_and_bad_input_is_refused(client):
    assert add(client, subject=" ").status_code == 400
    assert add(client, subject="x" * 151).status_code == 400
    assert add(client, har=(io.BytesIO(b"\xff\xfe\x00"), "bad.har")).status_code == 400
    assert client.get("/api/tickets").json == []


def test_resolving_needs_a_root_cause(client):
    add(client)
    assert client.post("/tickets/1/status", data={"status": "resolved"}).status_code == 400
    assert client.post("/tickets/1/status", data={"status": "resolved", "note": "Old link"}).status_code == 302
    ticket = client.get("/api/tickets/1").json
    assert (ticket["status"], ticket["root_cause"]) == ("resolved", "Old link")
    assert client.post("/tickets/1/status", data={"status": "waiting"}).status_code == 400


def test_filter_and_unknown_ticket(client):
    add(client)
    assert "How do I export?" in client.get("/?status=open").text
    assert "No tickets here yet" in client.get("/?status=resolved").text
    assert client.get("/tickets/99").status_code == 404
    assert client.post("/tickets/99/status", data={"status": "open"}).status_code == 404


def test_customer_text_is_escaped(client):
    add(client, subject="<script>alert(1)</script>")
    assert "<script>alert" not in client.get("/tickets/1").text


def test_other_websites_cannot_post(client):
    assert client.post("/tickets", headers={"Origin": "https://evil.example"}).status_code == 403


def test_crash_gives_an_id_that_is_in_the_log(client, tmp_path, monkeypatch):
    def crash(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr(support_desk, "run_triage", crash)
    response = add(client)
    request_id = response.headers["X-Request-ID"]
    assert response.status_code == 500 and request_id in response.text and "boom" not in response.text
    log = (tmp_path / "logs" / "app.log").read_text()
    assert f"ERROR support_desk request={request_id}" in log and "RuntimeError: boom" in log

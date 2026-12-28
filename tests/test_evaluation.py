from evaluation.evaluate import load, score
from support_desk.triage import READ_FIRST, run_triage


def test_public_tickets_are_still_sorted_well():
    results = score(load("bitext_tickets.json", "test"))
    assert sum(triage["category"] == ticket["category"] for ticket, triage in results) >= 100


def test_unclear_ticket_is_marked_for_a_person():
    unclear = run_triage("The parrot is sitting on the roof", "Please look at this today.", {})
    assert unclear["next_steps"][0] == READ_FIRST and unclear["severity"] == "medium"
    question = run_triage("How do I change the photo?", "", {})
    assert READ_FIRST not in question["next_steps"] and question["severity"] == "low"

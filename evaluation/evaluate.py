"""Measure how well the triage sorts labelled tickets.

Usage: python evaluation/evaluate.py [--half tune|test] [--show] [--ai] [--write]

Every second ticket is in the "tune" half, used to improve the rules. The score that counts is
the "test" half: its wrong answers must not be read (--show) while changing the rules.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from support_desk.triage import READ_FIRST, run_triage  # noqa: E402

SETS = {"Sample tickets (written for this project)": "sample_tickets.json", "Bitext tickets (public dataset)": "bitext_tickets.json"}


def score(tickets, use_ai=False):
    """Triage every ticket. Returns pairs of (ticket, triage)."""
    return [(t, run_triage(t["subject"], t["description"], {}, use_ai)) for t in tickets]


def load(name, half):
    return json.loads((HERE / name).read_text(encoding="utf-8"))[0 if half == "tune" else 1::2]


def table(results):
    total, right = Counter(), Counter()
    for ticket, triage in results:
        total[ticket["category"]] += 1
        right[ticket["category"]] += triage["category"] == ticket["category"]
    rows = [f"| {name} | {right[name]} of {total[name]} |" for name in total]
    return ["| Category | Sorted correctly |", "|---|---|", *rows,
            f"| **All** | **{right.total()} of {total.total()} ({100 * right.total() / total.total():.0f}%)** |"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--half", choices=["tune", "test"], default="test")
    parser.add_argument("--show", action="store_true", help="list the wrong answers")
    parser.add_argument("--ai", action="store_true", help="use Claude: one paid API call for each ticket")
    parser.add_argument("--write", action="store_true", help="save the result as RESULTS.md")
    options = parser.parse_args()

    lines = []
    for title, name in SETS.items():
        results = score(load(name, options.half), options.ai)
        if options.ai and any(triage["source"] != "ai" for _, triage in results):
            sys.exit("The AI did not answer every ticket, so there is no AI score. Check ANTHROPIC_API_KEY.")
        lines += [f"## {title}", "", *table(results), ""]
        security = [triage for ticket, triage in results if ticket["category"] == "security"]
        others = [triage for ticket, triage in results if ticket["category"] != "security"]
        if security:
            lines += [f"- Security tickets escalated: {sum(bool(t['escalation_reasons']) for t in security)} of {len(security)}"]
        lines += [f"- Other tickets escalated by mistake: {sum(bool(t['escalation_reasons']) for t in others)} of {len(others)}", ""]
        wrong = [triage for ticket, triage in results if triage["category"] != ticket["category"]]
        marked = sum(READ_FIRST in triage["next_steps"] for triage in wrong)
        lines[-1:] = [f"- Wrongly sorted tickets that were marked for a person to read: {marked} of {len(wrong)}", ""]
        if options.show:
            lines += [f"- {t['category']} -> {r['category']}: {t['subject']} | {t['description']}"
                      for t, r in results if r["category"] != t["category"]] + [""]
    text = "\n".join(lines)
    print(text)
    if options.write:
        kind = "Claude" if options.ai else "The fallback rules, without AI,"
        intro = (f"# Triage results\n\n{kind} on tickets that were not used to improve the rules. "
                 "Written by `python evaluation/evaluate.py --write`.\n\n")
        (HERE / "RESULTS.md").write_text(intro + text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

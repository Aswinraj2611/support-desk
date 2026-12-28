"""Turns the raw evidence a customer sends (logs, HAR files) into short facts."""

import json
import re
from collections import Counter
from urllib.parse import urlsplit

SLOW_MS = 3000

LEVEL = re.compile(r"\b(CRITICAL|FATAL|ERROR|WARNING|WARN)\b")
EXCEPTION = re.compile(r"\b([A-Z]\w*(?:Error|Exception))\b")
# Parts of a line that differ each time the same error happens.
CHANGING = [
    re.compile(r"^\[?\d{4}-\d\d-\d\d[T ][\d:.,]+(?:Z|[+-]\d\d:?\d\d)?\]?\s*"),
    re.compile(r"\b[0-9a-f]{8}-[0-9a-f-]{27}\b", re.I),
    re.compile(r"\d+"),
]

SECRETS = [
    (re.compile(r"\b(Bearer|Basic)\s+[\w.~+/=-]+", re.I), r"\1 [hidden]"),
    (re.compile(r"((?:password|passwd|secret|token|api[_-]?key|cookie)\"?\s*[=:]\s*\"?)[^\s\"&,;]+", re.I), r"\1[hidden]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[email]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[number]"),
]


def redact(text):
    """Hide passwords, tokens, email addresses and card-like numbers."""
    for pattern, replacement in SECRETS:
        text = pattern.sub(replacement, text)
    return text


def analyse_log(text):
    """Group repeated errors, so 500 lines become a few counted problems."""
    counts, examples, levels = Counter(), {}, Counter()
    for line in redact(text).splitlines():
        level = LEVEL.search(line)
        exception = EXCEPTION.search(line)
        if not level and not exception:
            continue
        levels["WARNING" if level and level[1].startswith("WARN") else "ERROR"] += 1
        key = line
        for pattern in CHANGING:
            key = pattern.sub("#", key)
        counts[key] += 1
        examples.setdefault(key, line.strip()[:300])
    return {
        "errors": levels["ERROR"],
        "warnings": levels["WARNING"],
        "groups": [{"count": n, "example": examples[key]} for key, n in counts.most_common(10)],
    }


def analyse_har(text):
    """Find failed and slow requests in a HAR file (browser DevTools > Network > Save all as HAR).

    Only the method, address without its query, status and time are kept,
    because a HAR file also holds cookies and login tokens.
    """
    try:
        entries = json.loads(text)["log"]["entries"]
        requests = [
            {
                "method": str(e["request"]["method"]),
                "url": redact(_without_query(e["request"]["url"])),
                "status": int(e["response"]["status"]),
                "ms": round(float(e["time"])),
            }
            for e in entries
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError("This is not a valid HAR file.") from error
    # Browsers record status 0 when no answer came back (blocked, offline, CORS).
    return {
        "total": len(requests),
        "failed": [r for r in requests if r["status"] == 0 or r["status"] >= 400][:20],
        "slow": sorted((r for r in requests if r["ms"] >= SLOW_MS), key=lambda r: -r["ms"])[:10],
    }


def _without_query(url):
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.hostname or ''}{f':{parts.port}' if parts.port else ''}{parts.path}"

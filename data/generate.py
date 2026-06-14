"""Write the bundled corpus and its ground truth, by construction.

Four sources in four formats, the way real company knowledge actually lives:
a handbook (markdown), an FAQ (json), an exported wiki (html), and a policies
file (plaintext). Into them are planted, on purpose and recorded in truth.json:

  - two VALUE conflicts: the refund window (30 vs 14 days) and the Team plan
    price ($10 vs $8), each stated differently by two sources;
  - one SEMANTIC conflict: the handbook says "available in every region", the
    FAQ says "not offered in the EU". They share no number, so the deterministic
    rule cannot see it. That gap is the case for the model layer;
  - one DUPLICATE: the data-export line, identical in the handbook and the wiki;
  - one STALE source: the policies file is dated 2023, past the freshness window.

The tests score the pipeline against this file, so "it found the conflicts"
means recall against a known answer, not that the code merely ran.

    python data/generate.py
"""

from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent
SOURCES = DATA / "sources"

HANDBOOK = """\
# Acme Cloud Handbook

## Refund window
Customers can request a full refund within 30 days of purchase, no questions asked.

## Team plan pricing
The Team plan is $10 per user per month, billed annually.

## Supported regions
The product is available in every region worldwide, with no geographic restrictions.

## Single sign-on
SSO is available on the Business plan and uses SAML 2.0.

## Data export
You can export all of your data as CSV at any time from the account settings.
"""

FAQ = [
    {"q": "What is the refund window?",
     "a": "Refunds are available within 14 days of the purchase date."},
    {"q": "Do you support single sign-on?",
     "a": "Yes, SSO is included on the Business plan."},
    {"q": "Is the product available in the EU?",
     "a": "The product is not offered in the EU at this time."},
    {"q": "How do I contact support?",
     "a": "Email support@example.com and the team will reply within one business day."},
]

WIKI = """\
<html><head><title>Engineering Wiki</title></head><body>
<h1>Engineering Wiki</h1>
<h2>Team plan pricing</h2>
<p>The Team plan costs $8 per user per month on the current price list.</p>
<h2>Data export</h2>
<p>You can export all of your data as CSV at any time from the account settings.</p>
<h2>Status page</h2>
<p>Live uptime is published at status.example.com and refreshed every minute.</p>
</body></html>
"""

POLICIES = """\
Section: Data retention
Deleted files are kept for 7 days before they are permanently removed from our servers.

Section: Acceptable use
Accounts used for sending spam are suspended without notice.
"""

MANIFEST = [
    {"id": "handbook", "kind": "markdown", "path": "handbook.md", "version": "2026-05-01"},
    {"id": "faq", "kind": "faq", "path": "faq.json", "version": "2026-05-20"},
    {"id": "wiki", "kind": "html", "path": "wiki.html", "version": "2026-04-15"},
    {"id": "policies", "kind": "text", "path": "policies.txt", "version": "2023-01-10"},
]

TRUTH = {
    "as_of": "2026-06-14",
    "freshness_days": 365,
    "sources": [
        {"id": "handbook", "version": "2026-05-01", "stale": False},
        {"id": "faq", "version": "2026-05-20", "stale": False},
        {"id": "wiki", "version": "2026-04-15", "stale": False},
        {"id": "policies", "version": "2023-01-10", "stale": True},
    ],
    "value_conflicts": [
        {"topic": "refund window", "sources": ["handbook", "faq"], "values": ["30", "14"]},
        {"topic": "team plan pricing", "sources": ["handbook", "wiki"], "values": ["10", "8"]},
    ],
    "semantic_conflicts": [
        {"topic": "availability in the EU", "sources": ["handbook", "faq"],
         "note": "no shared number, so the deterministic rule cannot see it; the model layer is"},
    ],
    "duplicates": [
        {"topic": "data export", "sources": ["handbook", "wiki"]},
    ],
    "stale_sources": ["policies"],
    "answerable": [
        {"q": "What is the refund window?", "sources": ["handbook", "faq"], "conflicted": True},
        {"q": "How much is the Team plan per user?", "sources": ["handbook", "wiki"], "conflicted": True},
        {"q": "Is single sign-on supported?", "sources": ["handbook", "faq"], "conflicted": False},
        {"q": "How long are deleted files kept?", "sources": ["policies"], "conflicted": False, "stale": True},
        {"q": "How do I contact support?", "sources": ["faq"], "conflicted": False},
        {"q": "SAML", "sources": ["handbook"], "conflicted": False},
        {"q": "retention", "sources": ["policies"], "conflicted": False, "stale": True},
    ],
    "abstain": ["What is your stock price?", "Is there an Android app?"],
}


def main() -> None:
    SOURCES.mkdir(parents=True, exist_ok=True)
    (SOURCES / "handbook.md").write_text(HANDBOOK)
    (SOURCES / "faq.json").write_text(json.dumps(FAQ, indent=2) + "\n")
    (SOURCES / "wiki.html").write_text(WIKI)
    (SOURCES / "policies.txt").write_text(POLICIES)
    (DATA / "sources.json").write_text(json.dumps(MANIFEST, indent=2) + "\n")
    (DATA / "truth.json").write_text(json.dumps(TRUTH, indent=2) + "\n")
    print(f"wrote 4 sources to {SOURCES}")
    print(f"wrote manifest + truth to {DATA}")


if __name__ == "__main__":
    main()

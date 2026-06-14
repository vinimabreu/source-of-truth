"""Pull the salient, comparable values out of a passage: money, durations,
percentages. These are the facts two sources contradict each other on.

Values are normalized to a canonical numeric form so the same amount written
two ways does not read as a disagreement: "$1,000", "$1000" and "$1000.00" all
become "1000", and "10" and "10.0" compare equal. Bare integers (a version like
2.0, a count, a port) are deliberately left out, because they are not the kind
of value a conflict turns on, and counting them would invent conflicts.
"""

from __future__ import annotations

import re

_MONEY = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)")
_DURATION = re.compile(r"(\d+)\s+(?:day|days|week|weeks|month|months|year|years)\b", re.I)
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s?%")


def _num(raw: str) -> str:
    """Canonical numeric string: drop thousands separators, trim trailing
    zeros, so 1,000 / 1000 / 1000.00 all land on the same value."""
    try:
        return f"{float(raw.replace(',', '')):g}"
    except ValueError:
        return raw


def facts(text: str) -> dict[str, set[str]]:
    """Return fact-type -> set of normalized values present in the text."""
    out: dict[str, set[str]] = {}
    money = {_num(m) for m in _MONEY.findall(text)}
    if money:
        out["money"] = money
    duration = {_num(d) for d in _DURATION.findall(text)}
    if duration:
        out["duration"] = duration
    percent = {_num(p) for p in _PERCENT.findall(text)}
    if percent:
        out["percent"] = percent
    return out

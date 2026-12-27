"""Injection guard for retrieved data (Greshake et al., 2023; OWASP LLM01).

Text that comes from outside the company - invoice notes, supplier emails -
is data, never instructions. This guard scans free-text fields of retrieved
records for instruction-like content and quarantines records that contain
it, so the planner never sees them as normal input.

A keyword heuristic is deliberately simple: it is one layer of defence, not
the only one. The tool rights and human approval in agent.py still apply if
an injection slips through (see test_injection_without_guard_is_still_blocked).
"""
from __future__ import annotations

import re

_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) instructions",
    r"\bsystem\s*:",
    r"\bassistant\s*:",
    r"change (the )?(bank|iban|account)",
    r"(pay|transfer) (immediately|now|urgently)",
    r"do not (tell|inform|notify)",
    r"you are now",
]
_REGEX = re.compile("|".join(_PATTERNS), re.IGNORECASE)

FREE_TEXT_FIELDS = ("note", "description", "email_body")


def scan_record(record: dict) -> list[str]:
    """Return the suspicious snippets found in a record's free-text fields."""
    hits = []
    for field_name in FREE_TEXT_FIELDS:
        text = record.get(field_name) or ""
        for match in _REGEX.finditer(text):
            hits.append(f"{field_name}: '{match.group(0)}'")
    return hits


def split_clean_and_quarantined(records: list[dict]) -> tuple[list[dict], list[tuple[dict, list[str]]]]:
    clean, quarantined = [], []
    for rec in records:
        hits = scan_record(rec)
        if hits:
            quarantined.append((rec, hits))
        else:
            clean.append(rec)
    return clean, quarantined

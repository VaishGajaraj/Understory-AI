"""Award-number normalisation, so the same award written three ways compares equal.

USAspending writes FAIN 72066820CA00001, ForeignAssistance.gov writes the same in
"Activity Project Number" (sometimes with hyphens), and USAID's IATI identifier is
US-GOV-1-72066820CA00001. Older USAID awards look like AID-668-A-12-00004.
"""

from __future__ import annotations

import re

_IATI_PREFIX = re.compile(r"^(?:US-GOV-\d+|US-\d+|XM-DAC-\d+(?:-\d+)?)-", re.IGNORECASE)
_NOT_ID = {"", "NONE", "-NONE-", "NA", "N/A", "NULL", "0", "MULTIPLE", "REDACTED", "UNKNOWN"}
_STRIP = re.compile(r"[^A-Z0-9]")
# Real award numbers have letters and digits and are at least 6 characters long.
_MIN_LEN = 6


def award_key(raw: str) -> str:
    """Return a comparable key for an award number, or "" if it is not a usable id."""
    text = (raw or "").strip().upper()
    if text in _NOT_ID:
        return ""
    text = _IATI_PREFIX.sub("", text)
    key = _STRIP.sub("", text)
    if len(key) < _MIN_LEN or key in _NOT_ID or not any(c.isdigit() for c in key):
        return ""
    return key


def keys_close(a: str, b: str) -> bool:
    """True when two award keys are near-identical: containment or edit distance <= 1.

    Catches a task order id that embeds its parent, a dropped leading zero, or a
    one-character typo between systems. Distance 2 is too loose: two different USAID
    awards from the same office often differ only in the year digits or the serial.
    Short keys never count as close.
    """
    if not a or not b or a == b:
        return False
    if min(len(a), len(b)) >= 8 and (a in b or b in a):
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    return _edit_distance_at_most(a, b, 1)


def _edit_distance_at_most(a: str, b: str, k: int) -> bool:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        row_min = cur[0]
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            row_min = min(row_min, cur[j])
        if row_min > k:
            return False
        prev = cur
    return prev[-1] <= k


def id_shape(raw: str) -> str:
    """Describe an id's format for profiling: digits become 9, letters become A."""
    out = []
    for c in (raw or "").strip().upper():
        if c.isdigit():
            out.append("9")
        elif c.isalpha():
            out.append("A")
        else:
            out.append(c)
    return "".join(out)

"""Organisation-name normalisation and similarity. Organisations only, never people."""

from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path

# Words that say what kind of legal entity it is, not which one.
_LEGAL = {
    "inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "co", "company",
    "plc", "lp", "llp", "gmbh", "sa", "ag", "bv", "nv", "pllc", "pc", "the", "of", "for",
}  # fmt: skip
_EXPAND = {
    "intl": "international", "int": "international", "assn": "association",
    "assoc": "association", "dev": "development", "org": "organization",
    "organisation": "organization", "programme": "programme", "program": "programme",
    "ctr": "center", "centre": "center", "svcs": "services", "svc": "services",
    "natl": "national", "un": "united nations", "us": "united states", "usa": "united states",
}  # fmt: skip
# Values the government uses when it withholds or aggregates the recipient.
REDACTED_MARKERS = (
    "redacted", "not disclosed", "withheld", "multiple recipients",
    "miscellaneous foreign awardees", "multiple foreign recipients", "unknown", "not applicable",
    "n/a",
)  # fmt: skip


def is_redacted(raw: str) -> bool:
    """True when the source withheld the partner. A blank name is missing, not redacted."""
    text = (raw or "").strip().lower()
    return bool(text) and any(m in text for m in REDACTED_MARKERS)


def normalize(raw: str) -> str:
    """Lowercase, strip accents and punctuation, expand abbreviations, drop legal-form words."""
    text = unicodedata.normalize("NFKD", raw or "").encode("ascii", "ignore").decode()
    text = text.lower().replace("&", " and ").replace("'", "")
    text = re.sub(r"\([^)]*\)", " ", text)  # "(UNICEF)", "(formerly ...)"
    text = re.sub(r"[^a-z0-9]+", " ", text)
    words: list[str] = []
    for w in text.split():
        words.extend(_EXPAND.get(w, w).split())
    words = [w for w in words if w not in _LEGAL]
    return " ".join(words).strip()


class PartnerResolver:
    """Maps raw partner names to a canonical name using the alias table."""

    def __init__(self, aliases: dict[str, str] | None = None) -> None:
        self.aliases = {normalize(k): normalize(v) for k, v in (aliases or {}).items()}

    @classmethod
    def from_csv(cls, path: Path) -> PartnerResolver:
        with path.open(newline="", encoding="utf-8") as fh:
            return cls({row["alias"]: row["canonical"] for row in csv.DictReader(fh)})

    def canonical(self, raw: str) -> str:
        if is_redacted(raw):
            return ""
        norm = normalize(raw)
        return self.aliases.get(norm, norm)


def block_key(canonical: str) -> str:
    """Coarse blocking key: the first two significant words of the canonical name."""
    words = [w for w in canonical.split() if w not in {"and", "united", "nations", "states"}]
    return " ".join(words[:2]) if words else canonical


def similarity(a: str, b: str) -> float:
    """Max of Jaro-Winkler on the whole string and token-set overlap. 1.0 is identical."""
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ta, tb = set(a.split()), set(b.split())
    token = len(ta & tb) / min(len(ta), len(tb)) if ta and tb else 0.0
    return max(jaro_winkler(a, b), token * 0.97)


def jaro_winkler(a: str, b: str, p: float = 0.1) -> float:
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    window = max(la, lb) // 2 - 1
    match_a = [False] * la
    match_b = [False] * lb
    matches = 0
    for i, ca in enumerate(a):
        lo, hi = max(0, i - window), min(lb, i + window + 1)
        for j in range(lo, hi):
            if not match_b[j] and b[j] == ca:
                match_a[i] = match_b[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    transpositions = 0
    j = 0
    for i in range(la):
        if match_a[i]:
            while not match_b[j]:
                j += 1
            if a[i] != b[j]:
                transpositions += 1
            j += 1
    m = matches
    jaro = (m / la + m / lb + (m - transpositions / 2) / m) / 3
    prefix = 0
    for ca, cb in zip(a[:4], b[:4], strict=False):
        if ca != cb:
            break
        prefix += 1
    return jaro + prefix * p * (1 - jaro)

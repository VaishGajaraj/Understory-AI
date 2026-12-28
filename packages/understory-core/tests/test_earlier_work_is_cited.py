"""Earlier work found while planning must reach the paper.

In September 2026 another team published the same basic method: 12-day Sentinel-1
coherence, scored against known forest loss. ``docs/BUILD_PLAN.md`` named it as the
closest earlier work on December 15. The whitepaper never did, and went on saying that
the details were ones "nobody has yet measured in public".

So every study that the plan's "Where the field is" section names must be named in the
whitepaper's text and listed in its references. This can't find a paper nobody has
looked for: that still takes a search.
"""

from __future__ import annotations

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[3] / "docs"


def _part(name: str, start: str) -> str:
    """One section of a document, from its heading to the next heading of that level."""
    text = (DOCS / name).read_text(encoding="utf-8")
    found = re.search(rf"^## {start}.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    assert found, f"no section {start!r} in {name}"
    return found.group(1)


def _studies(text: str) -> set[str]:
    return set(re.findall(r"(\w+)\s+et\s+al\b", text))


def test_the_plan_names_the_closest_earlier_work():
    assert _studies(_part("BUILD_PLAN.md", "Where the field is"))


def test_every_study_the_plan_names_is_in_the_paper():
    paper = (DOCS / "WHITEPAPER.md").read_text(encoding="utf-8")
    listed = _part("WHITEPAPER.md", "References")
    body = paper.replace(listed, "")
    named = _studies(_part("BUILD_PLAN.md", "Where the field is"))
    missing = {n for n in named if n not in listed or n not in body}
    assert not missing, f"named in the plan but not cited in the whitepaper: {sorted(missing)}"

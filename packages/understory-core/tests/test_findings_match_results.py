"""The headline findings say the same as their result files, in every place they are written.

The findings are written up twice, in ``results/public-coherence/README.md`` and in
``docs/WHITEPAPER.md``. When a study was rerun, one write-up was corrected and the
other was not, so the results page went on saying that gate 4 fails at ten of twelve
sites after the paper and the result file said seven.

Each entry in ``STATED`` works a number out from its result file and builds the words
that state it. The words must be in both write-ups. To cover another finding, add an
entry. A finding with no entry is not checked, and neither is whether the study asked
the right question: only that the words match the file.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from statistics import mean, median
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "public-coherence"
WORDS = dict(
    enumerate(
        [
            "none",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        ]
    )
)


def _sites(name: str) -> list[dict[str, Any]]:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))["sites"]


def _pct(values: list[float]) -> str:
    return f"{100 * mean(values):.0f} %"


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


def finding(number: int) -> str:
    """One numbered finding from the results page."""
    text = (RESULTS / "README.md").read_text(encoding="utf-8")
    found = re.search(rf"^{number}\. (.*?)(?=^\d+\. |^#|\Z)", text, re.M | re.S)
    assert found, f"no finding {number} in the results page"
    return _flat(found.group(1))


def section(number: str) -> str:
    """One numbered section from the whitepaper."""
    text = (ROOT / "docs" / "WHITEPAPER.md").read_text(encoding="utf-8")
    found = re.search(rf"^### {re.escape(number)} (.*?)(?=^##)", text, re.M | re.S)
    assert found, f"no section {number} in the whitepaper"
    return _flat(found.group(1))


# Each function returns the words for the results page, then the words for the paper.
Stated = tuple[list[str], list[str]]


def two_signal_recall() -> Stated:
    sites = _sites("two-signal-watch")
    alone, both = (_pct([s[k] for s in sites]) for k in ("coherence watch", "both watch"))
    return [f"{alone} (coherence watch) to {both}"], [
        f"mean recall is {both}, against {alone} for the coherence watch"
    ]


def two_signal_held_out() -> Stated:
    def recall(watch: str) -> str:
        ways = [s["median_by_direction"].values() for s in _sites("two-signal-held-out")]
        return _pct([mean(w[f"{watch} recall"] for w in way) for way in ways])

    borrowed = f"{recall('nearby coherence watch')} to {recall('nearby both watch')}"
    own = f"{recall('self coherence watch')} to {recall('self both watch')}"
    return [borrowed, own], [borrowed, own]


def decay_signal() -> Stated:
    key = "recall at 1 %"
    pairs = [
        (s["estimate"]["two-signal watch"][key], s["estimate"]["two-signal watch with tau"][key])
        for s in _sites("decay-signal")
    ]
    lower = WORDS[sum(after < before for before, after in pairs)]
    means = " to ".join(_pct([p[i] for p in pairs]) for i in (0, 1))
    return [f"loses 1–3 at {lower}", means], [f"below zero at all {lower}", means]


def signal_choice() -> Stated:
    ways = ("chosen on west, scored on east", "chosen on east, scored on west")
    sites = _sites("signal-choice")
    agree = WORDS[sum(s[ways[0]]["chosen"] == s[ways[1]]["chosen"] for s in sites)]
    chosen, every = (
        _pct([s[w][f"recall, {k}"] for s in sites for w in ways]) for k in ("chosen", "all three")
    )
    assert chosen == every, "the write-ups say the two are equal"
    return [f"agree at {agree} sites", f"both find {chosen}"], [
        f"at only {agree} sites",
        f"both {chosen}",
    ]


def gate_4() -> Stated:
    grades = {s["site"]: s["whole year, forest"]["gate 4"] for s in _sites("cband-priors")}
    fails = f"at {WORDS[list(grades.values()).count('FAIL')]} of twelve sites"
    passes = " and ".join(s.split("-")[0] for s, g in grades.items() if g == "PASS")
    return [fails, f"only {passes} pass for the whole year"], [fails]


def operating_points() -> Stated:
    sites = _sites("operating-points")
    loose, strict = ([s["points"][i] for s in sites] for i in (0, 2))
    recall = f"{_pct([p['recall'] for p in loose])} to {_pct([p['recall'] for p in strict])}"
    share = [
        f"{100 * median(p['share of alerts on 2020 clearing'] for p in points):.0f} %"
        for points in (loose, strict)
    ]
    return [recall, f"{share[0]} to {share[1]}"], [
        recall,
        f"median {share[0]}",
        f"rises to {share[1]}",
    ]


def label_audit() -> Stated:
    loose, strict = ([s["trials"][i] for s in _sites("label-audit")] for i in (0, 1))
    start, checked = (
        _pct([t[k]["mean recall"] for t in strict]) for k in ("unchecked", "top 64x checked")
    )
    top, clean = (
        _pct([t[k]["mean recall"] for t in loose]) for k in ("top 4x checked", "clean labels")
    )
    words = f"{start} to {checked}"
    return [words, f"{top} against {clean}"], [words, f"to {top}, against {clean}"]


def audit_sensitivity() -> Stated:
    strict = [s["trials"][1] for s in _sites("audit-sensitivity")]
    rough, sharp, clean, none = (
        _pct([t[k]["mean recall"] for t in strict])
        for k in (
            "sees three-quarters cleared",
            "sees a quarter cleared",
            "clean labels",
            "unchecked",
        )
    )
    return [
        f"mean recall of {rough}, against {sharp}",
        f"{clean} with clean labels and {none} unchecked",
    ], [
        f"{rough} for three-quarters, against {sharp}",
        f"{clean} with clean labels and {none} with no check",
    ]


def woodland_watch() -> Stated:
    key = "2020 clearings found"
    alone = [
        (s["woodland"]["watched alone"].get(key), s["forest"]["watched alone"][key])
        for s in _sites("woodland-watch")
    ]
    enough = [pair for pair in alone if pair[0] is not None]
    wood, forest = (_pct([pair[i] for pair in enough]) for i in (0, 1))
    words = f"{wood}, against {forest} for forest"
    return [words], [words]


# (finding in the results page, section of the whitepaper, what the result file says)
STATED: list[tuple[int, str, Callable[[], Stated]]] = [
    (30, "4.17", two_signal_recall),
    (31, "4.18", two_signal_held_out),
    (48, "4.33", decay_signal),
    (49, "4.34", signal_choice),
    (50, "4.35", gate_4),
    (52, "4.37", operating_points),
    (59, "4.44", label_audit),
    (60, "4.45", audit_sensitivity),
    (71, "4.56", woodland_watch),
]


@pytest.mark.parametrize(("number", "_section", "says"), STATED)
def test_the_results_page_says_what_the_file_says(
    number: int, _section: str, says: Callable[[], Stated]
):
    missing = [words for words in says()[0] if words not in finding(number)]
    assert not missing, f"finding {number} should say {missing}"


@pytest.mark.parametrize(("_number", "number", "says"), STATED)
def test_the_whitepaper_says_what_the_file_says(
    _number: int, number: str, says: Callable[[], Stated]
):
    missing = [words for words in says()[1] if words not in section(number)]
    assert not missing, f"section {number} should say {missing}"

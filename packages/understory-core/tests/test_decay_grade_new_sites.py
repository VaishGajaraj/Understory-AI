"""Code checks for the new-site test of the decay-time grade (not findings)."""

from __future__ import annotations

from typing import Any

from understory_core.decay_grade_new_sites import NEW_SITES, PREDICTIONS, outcome
from understory_core.public_coherence import SITES


def _result(tau: float | None, high: float, low: float) -> dict[str, Any]:
    return {
        "AUC, clearing above false alarm": {"tau": tau},
        "grade by tau": {
            "share of alerts on 2020 clearing, high grade": high,
            "share of alerts on 2020 clearing, low grade": low,
        },
    }


def test_outcome_rule() -> None:
    assert outcome(_result(0.80, 0.90, 0.50)) == "works"
    # A high AUC with too small a gap between grades is not enough.
    assert outcome(_result(0.80, 0.90, 0.80)) == "unclear"
    assert outcome(_result(0.65, 0.90, 0.50)) == "unclear"
    assert outcome(_result(0.55, 0.50, 0.50)) == "fails"
    assert outcome(_result(None, 0.0, 0.0)) == "unread"
    assert outcome({"status": "no-coherence-spring"}) == "unread"


def test_new_sites_are_new_and_each_has_a_prediction() -> None:
    assert set(NEW_SITES) == set(PREDICTIONS)
    used = {(s.lat_top, s.lon_left) for s in SITES.values()}
    assert not used & {(s.lat_top, s.lon_left) for s in NEW_SITES.values()}
    assert set(PREDICTIONS.values()) <= {"works", "fails"}

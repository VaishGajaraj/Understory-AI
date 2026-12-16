"""Code checks for alert confirmation (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.confirm_watch import confirmed, rates


def test_confirmed_needs_a_later_season_at_the_level() -> None:
    first = np.array([0, 0, 1, 1, 2, -1])
    ranks = [
        np.array([0.99, 0.99, 0.5, 0.5, 0.5, 0.99]),
        np.array([0.5, 0.995, 0.99, 0.99, 0.5, 0.99]),
        np.array([0.5, 0.5, 0.5, 0.991, 0.999, 0.99]),
    ]
    ok = confirmed(first, ranks, 0.99)
    # Spring alert 0 never ranks high again; alert 1 does in summer.
    # Summer alert 2 never ranks high in the fall; alert 3 does.
    # A fall alert has no later season, and an unflagged cell is never confirmed.
    assert ok.tolist() == [False, True, False, True, False, False]


def test_rates_score_found_clearings_and_false_alarms() -> None:
    flags = np.array([True, False, True, True])
    stable = np.array([True, True, False, False])
    cleared = ~stable
    assert rates(flags, stable, cleared) == {
        "2020 clearings found": 1.0,
        "false alarms on stable forest": 0.5,
    }

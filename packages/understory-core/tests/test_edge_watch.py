"""Code checks for the watch near earlier clearing (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.edge_watch import zone_masks, zone_scores


def test_zone_masks_nest_and_follow_distance() -> None:
    prior = np.zeros((1, 12))
    prior[0, 0] = 0.5
    zones = zone_masks(prior)
    assert zones["all forest"] is None
    near, wider = zones["within 2 cells"], zones["within 5 cells"]
    assert near is not None and wider is not None
    assert near[0].tolist() == [True] * 3 + [False] * 9
    assert wider[0].tolist() == [True] * 6 + [False] * 6


def test_zone_scores_count_clearing_outside_the_zone_as_missed() -> None:
    forest = np.ones(6, bool)
    cleared = np.array([True, True, False, False, False, False])
    stable = ~cleared
    watched = np.array([True, False, True, True, False, False])
    flags = np.array([True, False, True, False, False, False])
    s = zone_scores(flags, watched, forest, stable, cleared)
    assert s["share of 2020 clearing inside"] == 0.5
    assert s["share of 2020 clearing found"] == 0.5
    assert s["false alarms on watched stable forest"] == 0.5
    assert s["real share"] == 0.5

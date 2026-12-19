"""Offline tests for later clearing of flagged forest; no network."""

from __future__ import annotations

import numpy as np
from understory_core import later_clearing as lc


def test_lift_matched_on_distance_removes_a_frontier_effect():
    # Near old clearing, a tenth of the forest is cut later; far away, none.
    # The watch flags only near old clearing, and no more often on forest cut later.
    near = np.zeros((100, 100), bool)
    near[:, :50] = True
    distance = np.where(near, 1.0, 20.0)
    bands = lc.band_masks(distance)
    standing = np.ones((100, 100), bool)
    rng = np.random.default_rng(0)
    later = near & (rng.random((100, 100)) < 0.1)
    flagged = near & (rng.random((100, 100)) < 0.2)
    out = lc.lift(flagged, later, standing, bands)
    assert out["lift"] > 1.5
    assert 0.7 < out["lift matched on distance"] < 1.3


def test_lift_finds_a_real_warning():
    distance = np.full((100, 100), 5.0)
    bands = lc.band_masks(distance)
    standing = np.ones((100, 100), bool)
    rng = np.random.default_rng(1)
    flagged = rng.random((100, 100)) < 0.1
    later = np.where(flagged, rng.random((100, 100)) < 0.3, rng.random((100, 100)) < 0.03)
    out = lc.lift(flagged, later, standing, bands)
    assert out["lift matched on distance"] > 5
    assert out["by distance"]["over 2 to 10 cells"]["flagged cells"] == int(flagged.sum())


def test_band_masks_cover_every_cell_off_the_old_loss_once():
    distance = np.array([0.0, 1.0, 2.0, 3.0, 10.0, 11.0, np.inf])
    masks = lc.band_masks(distance)
    total = np.sum([m.astype(int) for m in masks.values()], axis=0)
    assert total.tolist() == [0, 1, 1, 1, 1, 1, 1]


def test_distance_to_loss_with_no_loss_is_infinite():
    assert np.isinf(lc.distance_to_loss(np.zeros((3, 3)))).all()


def test_lift_with_nothing_flagged_reports_counts_only():
    standing = np.ones((4, 4), bool)
    out = lc.lift(np.zeros((4, 4), bool), standing, standing, lc.band_masks(np.ones((4, 4))))
    assert out == {"flagged cells": 0, "unflagged cells": 16}


def test_first_alert_season_takes_the_earliest_season_past_the_threshold():
    low, high = np.array([0.1, 0.1, 0.1, 0.1]), np.array([0.1, 0.9, 0.1, 0.9])
    ranks = {
        "coherence spring": np.array([0.9, 0.1, 0.1, 0.1]),
        "vh-drop spring": low,
        "coherence summer": np.array([0.9, 0.1, 0.1, np.nan]),
        "vh-drop summer": high,
        "coherence fall": low,
        "vh-drop fall": np.array([0.1, 0.1, 0.9, 0.1]),
    }
    assert lc.first_alert_season(ranks, 0.5).tolist() == [0, 1, 2, 1]
    ranks["vh-drop fall"] = low
    assert lc.first_alert_season(ranks, 0.5).tolist() == [0, 1, -1, 1]


def test_season_shares_ignore_cells_never_flagged():
    first = np.array([0, 0, 2, -1])
    out = lc.season_shares(first, np.ones(4, bool))
    assert out == {"cells": 3, "spring": 0.6667, "summer": 0.0, "fall": 0.3333}


def test_matched_lift_counts_only_bands_with_both_groups():
    from understory_core.later_clearing import lift

    standing = np.ones(8, bool)
    flagged = np.array([True, True, True, True, False, False, False, False])
    later = np.array([True, True, False, False, True, False, False, False])
    near = np.array([True, True, False, False, True, True, True, True])
    far = ~near  # only flagged cells here, both cut later would inflate the lift
    out = lift(flagged, later, standing, {"near": near, "far": far})
    # near band: flagged 2 cut 2 of 2, unflagged 1 of 4 -> expected 0.5, observed 2
    assert out["lift matched on distance"] == 4.0


def test_first_alert_season_agrees_with_the_map_on_tied_cells():
    """A season tied at the cut-off passes exactly where the map's tie draw flags the cell."""
    import numpy as np
    from understory_core.later_clearing import first_alert_season
    from understory_core.thresholds import flag, tie_draw

    rng = np.random.default_rng(5)
    shape = (40, 50)
    ranks = {}
    for s in ("spring", "summer", "fall"):
        for sig in ("coherence", "vh-drop"):
            r = np.round(rng.random(shape), 2)
            r[rng.random(shape) < 0.05] = np.nan
            ranks[f"{sig} {s}"] = r
    score = np.nanmax(np.stack(list(ranks.values())), axis=0)
    threshold, share = 0.97, 0.4
    draw = tie_draw(score.shape, share)
    flagged = flag(score, threshold, share, draw)
    first = first_alert_season(ranks, threshold, draw)
    assert ((score == threshold) & draw).any()
    assert ((first >= 0) == flagged).all()

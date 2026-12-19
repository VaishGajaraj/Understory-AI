"""Offline tests for local threshold calibration; no network."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core import local_calibration as lc


def test_calibrate_flags_exactly_the_target_share_of_its_own_sample():
    ref = np.round(np.random.default_rng(0).normal(0.05, 0.02, 5000), 2)
    threshold, share = lc.calibrate(ref, 0.01)
    assert abs(lc.flagged_share(ref, threshold, share) - 0.01) < 1e-9
    assert np.isnan(lc.flagged_share(np.array([]), threshold, share))


def _gradient_tile(rng):
    """Stable forest whose coherence rises near a band of past loss on the left."""
    shape = (200, 200)
    loss = np.zeros(shape, bool)
    loss[:, :3] = True
    x = np.arange(shape[1])[None, :].repeat(shape[0], 0)
    layer = rng.normal(0.05, 0.01, shape) + 0.03 * np.exp(-(x - 3) / 4.0) * (x >= 3)
    stable = ~loss
    cleared = np.zeros(shape, bool)
    cleared[100:110, 150:160] = True
    stable &= ~cleared
    layer[cleared] += 0.1
    return layer, stable, cleared, loss


def test_a_clean_interior_patch_sets_too_low_a_threshold_but_a_scattered_sample_does_not():
    rng = np.random.default_rng(1)
    layer, stable, cleared, _ = _gradient_tile(rng)
    out = lc.patch_trials(layer, stable, cleared, 40, placements=100, rng=rng)
    assert out["scattered"]["false_alarm_p10_p50_p90"][1] < 0.015
    assert (
        out["patch"]["false_alarm_p10_p50_p90"][2] > out["scattered"]["false_alarm_p10_p50_p90"][2]
    )
    assert out["patch"]["recall_p10_p50_p90"][1] > 0.9


def test_false_alarms_concentrate_next_to_past_loss():
    rng = np.random.default_rng(2)
    layer, stable, _, loss = _gradient_tile(rng)
    rows = lc.false_alarms_by_distance(layer, stable, loss)
    assert rows[0]["false_alarm"] > 10 * max(rows[-2]["false_alarm"], 1e-4)


def test_spread_and_patch_trials_report_when_nothing_fits():
    rng = np.random.default_rng(3)
    layer = np.zeros((30, 30))
    stable = np.zeros((30, 30), bool)
    assert lc.spread_trials(layer, stable, 4, placements=5, rng=rng)["status"] == "no-stable-patch"
    assert lc.patch_trials(layer, stable, stable, 40, rng=rng)["status"] == "patch-larger-than-tile"


def test_calibrate_hits_its_rate_exactly_in_sample_on_a_small_sample():
    """25 distinct values at 1 %: linear interpolation flagged 4 % of them."""
    from understory_core.local_calibration import calibrate, flagged_share

    reference = np.linspace(0.30, 0.54, 25)
    threshold, share = calibrate(reference, 0.01)
    assert threshold == reference.max()
    assert flagged_share(reference, threshold, share) == pytest.approx(0.01)


def test_calibrate_refuses_an_empty_sample():
    from understory_core.local_calibration import calibrate

    with pytest.raises(ValueError, match="empty"):
        calibrate(np.array([]))


def test_spread_trials_never_count_a_cell_twice():
    from understory_core.local_calibration import spread_trials

    rng = np.random.default_rng(0)
    layer = rng.random((10, 20))
    stable = np.ones((10, 20), bool)
    # The 10 x 20 tile holds two non-overlapping 10 x 10 windows at most, and
    # only when they sit exactly side by side. Overlapping windows would make
    # every draw succeed; without overlap a third window never fits.
    out = spread_trials(layer, stable, 3, side=10, placements=50, rng=rng)
    assert out["status"] == "no-stable-patch"
    # Two do fit, side by side, when the first lands at either end, so
    # enough placements succeed for the design to be reported.
    two = spread_trials(layer, stable, 2, side=10, placements=2000, rng=rng)
    assert "status" not in two
    assert two["median_stable_cells"] == 200


def test_a_design_that_rarely_fits_reports_its_count_not_percentiles():
    rng = np.random.default_rng(0)
    layer = rng.random((50, 50))
    stable = np.zeros((50, 50), bool)
    stable[:7, :8] = True  # only the corner window is at least half stable
    out = lc.spread_trials(layer, stable, 1, side=10, placements=200, rng=rng)
    assert out["status"] == "too-few-placements"
    assert 0 < out["placements"] < lc.MIN_PLACEMENTS
    assert "false_alarm_p10_p50_p90" not in out


def test_distance_with_no_loss_in_the_tile_is_beyond_every_band():
    from understory_core.local_calibration import false_alarms_by_distance

    layer = np.linspace(0, 1, 400).reshape(20, 20)
    rows = false_alarms_by_distance(layer, np.ones((20, 20), bool), np.zeros((20, 20), bool))
    assert all(r["n"] == 0 for r in rows if r["cells_to"] is not None)

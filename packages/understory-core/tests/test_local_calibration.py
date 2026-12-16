"""Offline tests for local threshold calibration; no network."""

from __future__ import annotations

import numpy as np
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

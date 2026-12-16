"""Offline tests for the held-out check; no network."""

from __future__ import annotations

import numpy as np
from understory_core import held_out as ho


def _layers(rng, shape, summer_lift, fall_lift):
    out = {s: rng.normal(0.06, 0.02, shape) for s in ho.WATCH_SEASONS}
    out["summer"] = out["summer"] + summer_lift
    out["fall"] = out["fall"] + fall_lift
    return out


def test_rank_puts_ties_at_their_middle():
    ref = np.array([0.1, 0.2, 0.2, 0.3])
    assert np.allclose(ho._rank(ref, np.array([0.2, 0.05, 0.4])), [0.5, 0.0, 1.0])


def test_threshold_from_one_half_holds_on_the_other():
    rng = np.random.default_rng(1)
    shape = (120, 240)
    cleared = rng.random(shape) < 0.03
    layers = _layers(rng, shape, 0.0, 0.08 * cleared)
    out = ho.held_out_trials(layers, ~cleared, cleared, draws=10, rng=rng)
    for detector in ("year-end", "season-watch"):
        p10, p50, p90 = out[detector]["false_alarm_p10_p50_p90"]
        assert 0.004 < p50 < 0.02
        assert p90 < 0.03
        assert out[detector]["trials"] == 20


def test_watch_beats_year_end_when_the_signal_has_faded_by_fall():
    rng = np.random.default_rng(2)
    shape = (120, 240)
    cleared = rng.random(shape) < 0.03
    layers = _layers(rng, shape, 0.08 * cleared, 0.0)
    out = ho.held_out_trials(layers, ~cleared, cleared, draws=10, rng=rng)
    assert out["season-watch"]["recall_p10_p50_p90"][1] > 0.5
    assert out["year-end"]["recall_p10_p50_p90"][1] < 0.05


def test_too_few_calibration_cells_is_reported():
    rng = np.random.default_rng(3)
    shape = (20, 20)
    cleared = rng.random(shape) < 0.1
    layers = _layers(rng, shape, 0.0, 0.0)
    out = ho.held_out_trials(layers, ~cleared, cleared, draws=2, rng=rng)
    assert out["year-end"] == {"status": "too-few-cells"}


def test_threshold_set_on_intact_forest_overshoots_in_the_fragmented_half():
    rng = np.random.default_rng(4)
    shape = (120, 240)
    cleared = rng.random(shape) < 0.03
    near = np.zeros(shape, bool)
    near[:, 120:] = rng.random((120, 120)) < 0.5  # the east half is fragmented
    layers = _layers(rng, shape, 0.0, 0.08 * cleared + 0.04 * near)
    out = ho.held_out_trials(layers, ~cleared, cleared, draws=5, rng=rng, near_old_loss=near)
    assert out["stable_near_old_loss_share"]["east"] > 0.4
    assert out["stable_near_old_loss_share"]["west"] == 0.0
    by = out["median_by_direction"]
    assert (
        by["west-sets-east"]["year-end false_alarm"]
        > 5 * by["east-sets-west"]["year-end false_alarm"]
    )

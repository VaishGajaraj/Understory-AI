"""Offline tests for edge-matched, self and shifted calibration; no network."""

from __future__ import annotations

import numpy as np
from understory_core import matched_calibration as mc


def test_matched_draw_hits_the_share_and_refuses_when_short():
    rng = np.random.default_rng(0)
    near, far = np.arange(0, 400), np.arange(400, 2000)
    cells = mc.matched_draw(near, far, 0.3, 1000, rng)
    assert cells is not None
    assert np.sum(cells < 400) == 300
    assert len(np.unique(cells)) == 1000
    assert mc.matched_draw(near, far, 0.5, 1000, rng) is None


def test_centre_shift_ignores_a_few_percent_of_high_values():
    rng = np.random.default_rng(1)
    calib = rng.normal(0.06, 0.02, 5000)
    watched = rng.normal(0.09, 0.02, 5000)
    watched[:150] += 0.3  # 3 % cleared, far above forest
    values = {"fall": np.concatenate([calib, watched])}
    is_watched = np.arange(10000) >= 5000
    out = mc.centre_shifted(values, np.arange(5000), np.arange(5000, 10000), is_watched)
    assert abs(np.median(out["fall"][5150:]) - 0.06) < 0.004
    assert np.array_equal(out["fall"][:5000], calib)


def _layers(rng, shape, lift, offset):
    out = {s: rng.normal(0.06, 0.02, shape) + offset for s in mc.WATCH_SEASONS}
    out["fall"] = out["fall"] + lift
    return out


def test_shift_fixes_a_threshold_carried_to_a_brighter_half():
    rng = np.random.default_rng(2)
    shape = (120, 240)
    cleared = rng.random(shape) < 0.02
    offset = np.zeros(shape)
    offset[:, 120:] = 0.03  # the east half reads higher everywhere
    layers = _layers(rng, shape, 0.1 * cleared, offset)
    near = np.zeros(shape, bool)
    out = mc.matched_trials(layers, ~cleared, cleared, near, np.ones(shape, bool), draws=5, rng=rng)
    west_sets_east = out["west-sets-east"]
    assert west_sets_east["plain year-end false_alarm"] > 0.2
    assert west_sets_east["shifted year-end false_alarm"] < 0.03
    assert west_sets_east["self year-end false_alarm"] < 0.012
    assert west_sets_east["watched_forest_cleared_2020_share"] > 0.01

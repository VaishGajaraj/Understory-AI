"""Offline tests for sequential self-set thresholds; no network."""

from __future__ import annotations

import numpy as np
from understory_core import sequential_calibration as sc


def test_flag_hits_the_rate_with_ties():
    rng = np.random.default_rng(0)
    values = np.round(rng.normal(0.06, 0.02, 100_000), 2)
    flags = sc._flag(values, values, 0.01, rng)
    assert abs(flags.mean() - 0.01) < 0.002


def _layers(rng, shape, lifts):
    return {s: rng.normal(0.06, 0.02, shape) + lifts.get(s, 0.0) for s in sc.SEASONS}


def test_cleaning_recovers_clearings_hidden_by_earlier_ones():
    rng = np.random.default_rng(1)
    shape = (300, 300)
    u = rng.random(shape)
    spring = u < 0.003  # cleared early: fills the top tail every season
    summer = (u >= 0.003) & (u < 0.013)  # cleared mid-year: seen only in summer
    lifts = {"spring": 0.2 * spring, "summer": 0.2 * spring + 0.1 * summer, "fall": 0.2 * spring}
    layers = _layers(rng, shape, lifts)
    forest = np.ones(shape, bool)
    flags = sc.sequential_flags(layers, forest)
    out = sc.score(flags, ~(spring | summer), summer)
    assert out["cleaned-watch"]["recall"] > out["self-watch"]["recall"] + 0.2
    for name in out:
        assert out[name]["false_alarm"] <= 0.012

"""Offline tests for the sequential two-signal watch; no network."""

from __future__ import annotations

import numpy as np
from understory_core import two_signal_sequential as ts


def test_both_signals_and_cleaning_add_up():
    rng = np.random.default_rng(0)
    shape = (300, 300)
    u = rng.random(shape)
    early = u < 0.003  # cleared early: high coherence every season
    late_vh = (u >= 0.003) & (u < 0.005)  # seen only by a VH drop in summer
    signals = {
        "coherence": {s: rng.normal(0.0, 1.0, shape) + 5.0 * early for s in ts.GROWING},
        "vh-drop": {s: rng.normal(0.0, 1.0, shape) for s in ts.GROWING},
    }
    signals["vh-drop"]["summer"] = signals["vh-drop"]["summer"] + 6.0 * late_vh
    forest = np.ones(shape, bool)
    stable = ~(early | late_vh)
    out = ts.score(ts.sequential_flags(signals, forest), stable, late_vh)
    assert out["coherence cleaned-watch"]["recall"] < 0.1
    assert out["both cleaned-watch"]["recall"] >= out["both self-watch"]["recall"]
    assert out["both cleaned-watch"]["recall"] > 0.5
    for name in out:
        assert out[name]["false_alarm"] <= 0.012

"""Offline tests for held-out trials of the two-signal watch; no network."""

from __future__ import annotations

import numpy as np
from understory_core import two_signal_held_out as th


def _layers(rng, shape, cleared):
    layers = {k: rng.normal(0.0, 1.0, shape) for k in th.DETECTORS["both watch"]}
    layers["vh-drop spring"] = layers["vh-drop spring"] + 6.0 * cleared
    return layers


def test_both_watch_holds_the_rate_and_finds_what_coherence_misses():
    rng = np.random.default_rng(0)
    shape = (120, 160)
    cleared = rng.random(shape) < 0.02
    stable = ~cleared
    out = th.held_out_trials(
        _layers(rng, shape, cleared),
        stable,
        cleared,
        stable | cleared,
        rng=rng,
        draws=5,
        reference_cells=1000,
    )
    nearby_both = out["nearby both watch"]
    assert nearby_both["trials"] == 10
    assert 0.004 < nearby_both["false_alarm_p10_p50_p90"][1] < 0.02
    assert nearby_both["recall_p10_p50_p90"][1] > 0.8
    assert out["nearby coherence watch"]["recall_p10_p50_p90"][1] < 0.1
    assert set(out["median_by_direction"]) == {"east-sets-west", "west-sets-east"}


def test_self_sample_is_conservative_when_clearings_sit_in_it():
    rng = np.random.default_rng(1)
    shape = (120, 160)
    cleared = rng.random(shape) < 0.02
    stable = ~cleared
    out = th.held_out_trials(
        _layers(rng, shape, cleared),
        stable,
        cleared,
        stable | cleared,
        rng=rng,
        draws=5,
        reference_cells=1000,
    )
    assert out["self both watch"]["false_alarm_p10_p50_p90"][1] <= 0.011
    assert (
        out["self both watch"]["recall_p10_p50_p90"][1]
        <= out["nearby both watch"]["recall_p10_p50_p90"][1]
    )

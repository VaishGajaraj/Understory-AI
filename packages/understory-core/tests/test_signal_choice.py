"""Offline tests for choosing the watch's signals on half a tile; no network."""

from __future__ import annotations

import numpy as np
from understory_core import signal_choice as sc
from understory_core.two_signal_watch import BASELINE, GROWING


def _inputs(rng: np.random.Generator, shape: tuple[int, int]) -> dict:
    seasons = (BASELINE, *GROWING)
    cleared = np.zeros(shape, bool)
    cleared[::10] = True
    return {
        "coherence": {s: rng.normal(0.0, 1.0, shape) for s in seasons},
        "vh": {s: rng.normal(0.0, 1.0, shape) for s in seasons},
        "tau": {s: rng.normal(0.0, 1.0, shape) for s in GROWING},
        "valid": np.ones(shape, bool),
        "stable": ~cleared,
        "cleared": cleared,
    }


def test_every_nonempty_set_is_scored():
    assert len(sc.SETS) == 7
    assert sc.TWO in sc.SETS and sc.ALL in sc.SETS


def test_the_set_that_carries_the_signal_is_chosen_and_transfers():
    rng = np.random.default_rng(11)
    inputs = _inputs(rng, (200, 200))
    for s in GROWING:
        inputs["tau"][s][inputs["cleared"]] += 3.0
    west = sc.half_recalls(inputs, slice(0, 100))
    east = sc.half_recalls(inputs, slice(100, None))
    result = sc.trial(west, east)
    assert result["chosen"] == "tau"
    assert result["chosen minus two-signal"] > 0.5
    assert result["chosen minus all three"] > 0


def test_vh_drop_counts_a_fall_from_winter():
    rng = np.random.default_rng(12)
    inputs = _inputs(rng, (100, 100))
    for s in GROWING:
        inputs["vh"][s][inputs["cleared"]] -= 3.0
    recalls = sc.half_recalls(inputs, slice(None))
    assert recalls["vh-drop"] > 0.5 > recalls["coherence"]

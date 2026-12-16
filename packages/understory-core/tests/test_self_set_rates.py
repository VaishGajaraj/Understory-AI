"""Offline tests for the self-set watch at stricter budgets; no network."""

from __future__ import annotations

import numpy as np
from understory_core import self_set_rates as ssr
from understory_core.sequential_calibration import score
from understory_core.two_signal_sequential import sequential_flags
from understory_core.two_signal_watch import GROWING


def test_ceiling():
    assert ssr.ceiling(0.001, 0.1) == 0.01
    assert ssr.ceiling(0.01, 0.005) == 1.0
    assert ssr.ceiling(0.01, 0.0) == 1.0


def test_a_tight_budget_is_spent_on_clearings_first():
    rng = np.random.default_rng(8)
    shape = (200, 200)
    cleared = np.zeros(shape, bool)
    cleared[:, :10] = True  # 5 % of the forest
    forest = np.ones(shape, bool)
    stable = ~cleared
    signals = {
        "coherence": {s: rng.normal(0, 1, shape) + 4 * cleared for s in GROWING},
        "vh-drop": {s: rng.normal(0, 1, shape) + 4 * cleared for s in GROWING},
    }
    tight = score(sequential_flags(signals, forest, rate=0.003), stable, cleared)[
        "both cleaned-watch"
    ]
    assert tight["false_alarm"] < 0.003
    assert tight["recall"] <= ssr.ceiling(0.003, 0.05) + 0.01

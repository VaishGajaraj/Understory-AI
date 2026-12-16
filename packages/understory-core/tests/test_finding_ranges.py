"""Offline tests for the ranges on the watch's design choices; no network."""

from __future__ import annotations

import numpy as np
from understory_core import finding_ranges as fr


def _scene(seed: int = 5):
    rng = np.random.default_rng(seed)
    shape = (120, 120)
    cleared = np.zeros(shape, bool)
    cleared[:, :40] = True
    stable = ~cleared
    base = rng.normal(0.0, 1.0, shape)
    noise = rng.normal(0.0, 1.0, shape)
    scores = {
        "coherence year-end": base + 2.0 * cleared,
        "coherence watch": base + 2.0 * cleared,
        "vh-drop watch": noise + 0.2 * cleared,
        "both watch": np.maximum(base + 2.0 * cleared, noise) + 1.0 * cleared,
    }
    return scores, cleared, stable


def test_verdicts():
    assert fr.verdict([0.01, 0.2]) == "held"
    assert fr.verdict([-0.2, -0.01]) == "reversed"
    assert fr.verdict([-0.01, 0.2]) == "open"


def test_paired_draws_score_every_name_on_the_same_replicates():
    scores, cleared, stable = _scene()
    draws = fr.paired_draws(scores, cleared, stable, size=10, replicates=40)
    assert {len(d) for d in draws.values()} == {40}
    # Identical scores give identical draws, so their gain is exactly zero.
    assert np.array_equal(draws["coherence watch"], draws["coherence year-end"])


def test_choice_ranges_call_clear_gains_and_losses():
    scores, cleared, stable = _scene()
    out = fr.choice_ranges(scores, cleared, stable, size=10, replicates=60)
    choices = out["choices"]
    assert choices["watch every season, coherence"]["range"] == [0.0, 0.0]
    assert choices["watch every season, coherence"]["verdict"] == "open"
    assert choices["backscatter instead of coherence"]["verdict"] == "reversed"
    assert choices["add coherence to backscatter"]["verdict"] == "held"
    tally = fr.tally([out, {"status": "too-few-cells"}])
    assert tally["add coherence to backscatter"] == {"held": 1, "reversed": 0, "open": 0}

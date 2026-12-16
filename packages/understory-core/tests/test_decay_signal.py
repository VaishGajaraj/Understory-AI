"""Offline tests for the decay-time watch signal; no network."""

from __future__ import annotations

import numpy as np
from understory_core import decay_signal as ds
from understory_core.two_signal_watch import BASELINE, GROWING


def _layers(rng: np.random.Generator, shape: tuple[int, int]) -> dict[str, np.ndarray]:
    return {s: rng.normal(0.0, 1.0, shape) for s in (BASELINE, *GROWING)}


def test_tau_adds_recall_when_it_carries_the_signal():
    rng = np.random.default_rng(7)
    shape = (200, 200)
    cleared = np.zeros(shape, bool)
    cleared[:20] = True
    stable = ~cleared
    coherence, vh, tau = _layers(rng, shape), _layers(rng, shape), _layers(rng, shape)
    for s in GROWING:
        tau[s][cleared] += 4.0  # only the decay time sees the clearings
    scores = ds.decay_scores(coherence, vh, tau, stable)
    assert set(scores) == {ds.TWO, ds.TAU, ds.THREE}
    est = ds.point(scores, cleared, stable)
    assert est[ds.THREE]["recall at 1 %"] > est[ds.TWO]["recall at 1 %"] + 0.5
    assert est[ds.TAU]["recall at 1 %"] >= est[ds.THREE]["recall at 1 %"]


def test_an_empty_third_signal_costs_false_alarm_budget():
    rng = np.random.default_rng(8)
    shape = (200, 200)
    cleared = np.zeros(shape, bool)
    cleared[:20] = True
    stable = ~cleared
    coherence, vh, tau = _layers(rng, shape), _layers(rng, shape), _layers(rng, shape)
    for s in GROWING:
        coherence[s][cleared] += 3.0  # tau carries nothing
    scores = ds.decay_scores(coherence, vh, tau, stable)
    est = ds.point(scores, cleared, stable)
    assert est[ds.THREE]["recall at 1 %"] < est[ds.TWO]["recall at 1 %"]


def test_ranks_ignore_missing_tau():
    rng = np.random.default_rng(9)
    shape = (50, 50)
    stable = np.ones(shape, bool)
    coherence, vh, tau = _layers(rng, shape), _layers(rng, shape), _layers(rng, shape)
    for s in GROWING:
        tau[s][0, 0] = np.nan
    scores = ds.decay_scores(coherence, vh, tau, stable)
    assert np.isnan(scores[ds.TAU][0, 0])
    assert np.isfinite(scores[ds.THREE][0, 0])

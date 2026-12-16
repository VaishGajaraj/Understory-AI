"""Offline tests for the two-signal season watch; no network."""

from __future__ import annotations

import numpy as np
from understory_core import two_signal_watch as tw


def _scene(seed: int = 0):
    rng = np.random.default_rng(seed)
    shape = (200, 200)
    u = rng.random(shape)
    cleared = u < 0.02
    later = (u >= 0.02) & (u < 0.04)
    stable = u >= 0.04
    coherence = {s: rng.normal(0.06, 0.02, shape) for s in tw.GROWING}
    vh = {s: rng.normal(-14.0, 0.8, shape) for s in (tw.BASELINE, *tw.GROWING)}
    return rng, shape, cleared, later, stable, coherence, vh


def test_vh_watch_finds_a_spring_drop_that_coherence_misses():
    _, shape, cleared, later, stable, coherence, vh = _scene()
    vh["spring"] = vh["spring"] - 6.0 * cleared  # backscatter falls in spring only
    ranks = tw.signal_ranks(coherence, vh, stable)
    scores = {**ranks, **tw.watch_scores(ranks)}
    out = tw.compare(scores, stable, cleared, np.ones(shape, bool), control=later)
    assert out["vh-drop watch"] > 0.9
    assert out["coherence watch"] < 0.1
    assert out["vh-drop year-end"] < 0.1
    assert out["both watch"] > 0.8
    assert out["both watch control"] < 0.03


def test_both_watch_costs_little_where_only_coherence_sees_clearing():
    _, shape, cleared, later, stable, coherence, vh = _scene(1)
    coherence["fall"] = coherence["fall"] + 0.1 * cleared
    ranks = tw.signal_ranks(coherence, vh, stable)
    scores = {**ranks, **tw.watch_scores(ranks)}
    out = tw.compare(scores, stable, cleared, np.ones(shape, bool), control=later)
    assert out["coherence year-end"] > 0.9
    assert out["coherence year-end"] - 0.15 < out["both watch"] <= out["coherence year-end"]


def test_too_few_cells_is_reported():
    _, shape, cleared, _, stable, coherence, vh = _scene(2)
    ranks = tw.signal_ranks(coherence, vh, stable)
    out = tw.compare(tw.watch_scores(ranks), stable, cleared & False, np.ones(shape, bool))
    assert out == {"status": "too-few-cells"}


def test_third_signal_adds_vv_scores_only_when_given():
    _, shape, cleared, later, stable, coherence, vh = _scene(3)
    assert "three watch" not in tw.watch_scores(tw.signal_ranks(coherence, vh, stable))
    vv = {s: v + 0.0 for s, v in vh.items()}
    vv["summer"] = vv["summer"] - 6.0 * cleared
    ranks = tw.signal_ranks(coherence, vh, stable, vv)
    out = tw.compare(tw.watch_scores(ranks), stable, cleared, np.ones(shape, bool))
    assert out["vv-drop watch"] > 0.9
    assert out["three watch"] > 0.8
    assert out["both watch"] < 0.1

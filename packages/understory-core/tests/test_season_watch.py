"""Offline tests for the season watch; no network."""

from __future__ import annotations

import numpy as np
from understory_core import season_watch as sw


def test_stable_rank_puts_ties_at_their_middle():
    layer = np.array([[0.1, 0.2, 0.2, 0.3, np.nan]])
    stable = np.array([[True, True, True, True, False]])
    rank = sw.stable_rank(layer, stable)
    assert np.allclose(rank[0, :4], [0.125, 0.5, 0.5, 0.875])
    assert np.isnan(rank[0, 4])


def _layers(rng, shape, summer_lift):
    base = {s: rng.normal(0.06, 0.02, shape) for s in ("winter", "spring", "summer", "fall")}
    base["summer"] = base["summer"] + summer_lift
    return base


def test_watch_finds_clearings_seen_only_in_summer():
    rng = np.random.default_rng(0)
    shape = (200, 200)
    cleared = rng.random(shape) < 0.05
    stable = ~cleared
    layers = _layers(rng, shape, 0.08 * cleared)  # visible in Jun-Aug, faded by Sep-Nov
    scores = sw.watch_scores(layers, stable)
    out = sw.compare_watch(scores, stable, {"all-2020": cleared})
    recall = {k: v["all-2020"]["recall"] for k, v in out["scores"].items()}
    assert recall["watch"] > 0.5 > 0.05 > recall["fall"]
    assert out["best_season"]["all-2020"]["season"] == "summer"
    # Looking three times raises the threshold stable forest has to clear.
    assert out["scores"]["watch"]["threshold_rank"] > out["scores"]["fall"]["threshold_rank"]


def test_watch_costs_a_little_when_the_signal_is_already_at_year_end():
    rng = np.random.default_rng(1)
    shape = (200, 200)
    cleared = rng.random(shape) < 0.05
    stable = ~cleared
    layers = _layers(rng, shape, 0.0)
    layers["fall"] = layers["fall"] + 0.05 * cleared
    out = sw.compare_watch(sw.watch_scores(layers, stable), stable, {"all-2020": cleared})
    recall = {k: v["all-2020"]["recall"] for k, v in out["scores"].items()}
    assert recall["watch"] < recall["fall"]


def test_watch_needs_every_growing_season():
    layers = {"winter": np.zeros((5, 5)), "spring": np.zeros((5, 5)), "summer": None}
    scores = sw.watch_scores(layers, np.ones((5, 5), bool))
    assert "watch" not in scores and "spring" in scores

"""Offline tests for labels drawn from forest standing last year; no network."""

from __future__ import annotations

import numpy as np
from understory_core import standing_labels as sl


def _world(rng: np.random.Generator):
    n_stable, n_cleared = 40_000, 2_000
    stable = rng.normal(0, 1, (6, n_stable))
    cleared = rng.normal(4, 1, (6, n_cleared))
    # Labels a user has: stable forest plus this year's clearing, 4 % of it.
    pool_stable = rng.normal(0, 1, (6, 24_000))
    pool_cleared = rng.normal(4, 1, (6, 1_000))
    clean = rng.normal(0, 1, (6, 25_000))
    signals = np.concatenate([stable, cleared, clean, pool_stable, pool_cleared], axis=1)
    edges = np.cumsum([0, n_stable, n_cleared, 25_000, 25_000])
    groups = {
        "stable": np.arange(edges[0], edges[1]),
        "cleared": np.arange(edges[1], edges[2]),
    }
    pools = {
        "clean labels": np.arange(edges[2], edges[3]),
        "standing last year": np.arange(edges[3], edges[4]),
    }
    return signals, groups, pools


def test_clearing_in_the_labels_raises_a_strict_threshold_and_trimming_restores_it():
    rng = np.random.default_rng(5)
    signals, groups, pools = _world(rng)
    results = [sl.trial(signals, groups, pools, 16_000, 0.001, 0.04, rng) for _ in range(5)]
    clean = sl.summarize_trials(results, "clean labels")
    standing = sl.summarize_trials(results, "standing last year")
    trimmed = sl.summarize_trials(results, "standing last year, trimmed")
    assert standing["mean recall"] < 0.5 * clean["mean recall"]
    assert standing["median false alarms"] < 0.2 * clean["median false alarms"]
    assert trimmed["mean recall"] > 0.8 * clean["mean recall"]
    assert trimmed["median false alarms"] < 0.005


def test_summarize_trials_with_no_draws_is_empty():
    assert sl.summarize_trials([{}], "clean labels") == {}

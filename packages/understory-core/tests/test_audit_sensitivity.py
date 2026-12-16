"""Offline tests for checkers who see less; no network."""

from __future__ import annotations

import numpy as np
from understory_core import audit_sensitivity as aus


def _world(rng: np.random.Generator):
    stable = rng.normal(0, 1, (6, 40_000))
    cleared = rng.normal(4, 1, (6, 2_000))
    clean = rng.normal(0, 1, (6, 25_000))
    standing = np.concatenate([rng.normal(0, 1, (6, 24_250)), rng.normal(4, 1, (6, 750))], 1)
    signals = np.concatenate([stable, cleared, clean, standing], axis=1)
    edges = np.cumsum([0, 40_000, 2_000, 25_000, 25_000])
    groups = {"stable": np.arange(edges[0], edges[1]), "cleared": np.arange(edges[1], edges[2])}
    pools = {
        aus.CLEAN: np.arange(edges[2], edges[3]),
        aus.UNCHECKED: np.arange(edges[3], edges[4]),
    }
    # The clearings in the labels are each lost by 30 %: only the quarter-checker sees them.
    lost = np.zeros(signals.shape[1])
    lost[edges[1] : edges[2]] = 1.0
    lost[edges[4] - 750 : edges[4]] = 0.3
    return signals, groups, pools, lost


def test_a_checker_who_misses_the_clearings_gains_nothing():
    rng = np.random.default_rng(11)
    signals, groups, pools, lost = _world(rng)
    results = [aus.trial(signals, groups, pools, lost, rng) for _ in range(4)]
    clean = aus.summarize(results, 0.001, aus.CLEAN)
    unchecked = aus.summarize(results, 0.001, aus.UNCHECKED)
    sharp = aus.summarize(results, 0.001, "sees a quarter cleared")
    blunt = aus.summarize(results, 0.001, "sees half cleared")
    cloudy = aus.summarize(results, 0.001, "misses half to cloud")
    assert sharp["mean recall"] > 0.9 * clean["mean recall"]
    assert blunt["mean recall"] == unchecked["mean recall"]
    assert unchecked["mean recall"] < cloudy["mean recall"] < sharp["mean recall"]
    dropped = aus.summarize(results, 0.001, "half under cloud, dropped")
    assert dropped["mean recall"] > 0.9 * clean["mean recall"]


def test_checker_view_misses_about_the_share_asked():
    rng = np.random.default_rng(1)
    lost = np.ones(100_000)
    assert aus.checker_view(lost, 0.25, 0.0, False, rng).all()
    seen = aus.checker_view(lost, 0.25, 0.25, False, rng).mean()
    assert 0.74 < seen < 0.76
    assert not aus.checker_view(lost * 0.4, 0.5, 0.0, False, rng).any()
    # Dropping what cloud hides drops every cleared cell and a share of the rest.
    standing = np.zeros(100_000)
    assert aus.checker_view(lost, 0.25, 0.5, True, rng).all()
    assert 0.49 < aus.checker_view(standing, 0.25, 0.5, True, rng).mean() < 0.51


def test_summarize_with_no_draws_is_empty():
    assert aus.summarize([], 0.01, aus.CLEAN) == {}

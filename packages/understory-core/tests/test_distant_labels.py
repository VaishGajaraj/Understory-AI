"""Offline tests for labels drawn far from old clearing; no network."""

from __future__ import annotations

import numpy as np
from understory_core import distant_labels as dl


def _world(rng: np.random.Generator, far_mean: float):
    """Stable forest near edges scores higher; this year's clearing sits near edges."""
    near = rng.normal(0.5, 1, (6, 20_000))
    deep = rng.normal(0, 1, (6, 20_000))
    cleared = rng.normal(4, 1, (6, 2_000))
    clean = np.concatenate([rng.normal(0.5, 1, (6, 12_500)), rng.normal(0, 1, (6, 12_500))], 1)
    # Labels next to old clearing hold 4 % of this year's clearing; far labels hold none.
    standing = np.concatenate(
        [rng.normal(0.25, 1, (6, 24_000)), rng.normal(4, 1, (6, 1_000))], axis=1
    )
    far = rng.normal(far_mean, 1, (6, 25_000))
    signals = np.concatenate([near, deep, cleared, clean, standing, far], axis=1)
    edges = np.cumsum([0, 20_000, 20_000, 2_000, 25_000, 25_000, 25_000])
    groups = {
        "stable": np.arange(edges[0], edges[2]),
        "near edges": np.arange(edges[0], edges[1]),
        "cleared": np.arange(edges[2], edges[3]),
    }
    pools = {
        dl.CLEAN: np.arange(edges[3], edges[4]),
        dl.pool_name(0): np.arange(edges[4], edges[5]),
        dl.pool_name(10): np.arange(edges[5], edges[6]),
    }
    return signals, groups, pools


def test_far_labels_restore_recall_but_quiet_ones_overshoot_near_edges():
    rng = np.random.default_rng(3)
    signals, groups, pools = _world(rng, far_mean=-0.2)
    results = [dl.trial(signals, groups, pools, 16_000, 0.001, rng) for _ in range(5)]
    clean = dl.summarize(results, dl.CLEAN)
    standing = dl.summarize(results, dl.pool_name(0))
    far = dl.summarize(results, dl.pool_name(10))
    assert standing["mean recall"] < 0.5 * clean["mean recall"]
    assert far["mean recall"] >= clean["mean recall"]
    assert far["median false alarms"] > 1.5 * clean["median false alarms"]
    assert far["median false alarms near edges"] > far["median false alarms"]


def test_a_pool_smaller_than_the_sample_is_skipped():
    rng = np.random.default_rng(4)
    signals, groups, pools = _world(rng, far_mean=0.0)
    pools[dl.pool_name(30)] = pools[dl.pool_name(10)][:100]
    out = dl.trial(signals, groups, pools, 16_000, 0.01, rng)
    assert dl.pool_name(30) not in out
    assert dl.summarize([out], dl.pool_name(30)) == {}


def test_distance_with_no_old_clearing_is_infinite():
    prior = np.zeros((4, 4))
    assert np.isinf(dl.distance_to_old_clearing(prior)).all()
    prior[0, 0] = 1.0
    d = dl.distance_to_old_clearing(prior)
    assert d[0, 0] == 0 and d[0, 3] == 3

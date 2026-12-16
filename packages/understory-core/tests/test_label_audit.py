"""Offline tests for checking only the top-scoring labels; no network."""

from __future__ import annotations

import numpy as np
from understory_core import label_audit as la


def _world(rng: np.random.Generator):
    stable = rng.normal(0, 1, (6, 40_000))
    cleared = rng.normal(4, 1, (6, 2_000))
    clean = rng.normal(0, 1, (6, 25_000))
    # Labels a user has: stable forest plus this year's clearing, 3 % of it.
    standing = np.concatenate([rng.normal(0, 1, (6, 24_250)), rng.normal(4, 1, (6, 750))], 1)
    signals = np.concatenate([stable, cleared, clean, standing], axis=1)
    edges = np.cumsum([0, 40_000, 2_000, 25_000, 25_000])
    groups = {"stable": np.arange(edges[0], edges[1]), "cleared": np.arange(edges[1], edges[2])}
    pools = {la.CLEAN: np.arange(edges[2], edges[3]), la.UNCHECKED: np.arange(edges[3], edges[4])}
    visible = np.zeros(signals.shape[1], bool)
    visible[edges[1] : edges[2]] = True
    visible[edges[4] - 750 : edges[4]] = True
    return signals, groups, pools, visible


def test_checking_the_top_of_the_sample_restores_a_strict_rate():
    rng = np.random.default_rng(7)
    signals, groups, pools, visible = _world(rng)
    results = [la.trial(signals, groups, pools, visible, rng) for _ in range(4)]
    clean = la.summarize(results, 0.001, la.CLEAN)
    unchecked = la.summarize(results, 0.001, la.UNCHECKED)
    once = la.summarize(results, 0.001, la.checked_name(1))
    deep = la.summarize(results, 0.001, la.checked_name(64))
    assert unchecked["mean recall"] < 0.5 * clean["mean recall"]
    # Checking only the 16 cells above the threshold leaves clearings just below it.
    assert once["mean recall"] < 0.9 * clean["mean recall"]
    assert deep["mean recall"] > 0.9 * clean["mean recall"]
    assert deep["median false alarms"] < 2 * 0.001
    assert deep["cells checked"] == 1024
    assert deep["mean cells dropped"] > 450  # about all 480 clearings in the sample


def test_audit_drops_only_visible_cells_from_the_top():
    sample = np.arange(10)
    scores = np.arange(10, dtype=float)
    visible = np.zeros(10, bool)
    visible[[9, 2]] = True
    kept, checked, dropped = la.audit(sample, scores, visible, 0.1, 3)
    assert checked == 3 and dropped == 1
    assert 9 not in kept and 2 in kept and kept.size == 9


def test_summarize_with_no_draws_is_empty():
    assert la.summarize([], 0.01, la.CLEAN) == {}

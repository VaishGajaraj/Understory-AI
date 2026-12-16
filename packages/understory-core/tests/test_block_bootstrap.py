"""Offline tests for the spatial block bootstrap; no network."""

from __future__ import annotations

import numpy as np
from understory_core import block_bootstrap as bb
from understory_core.public_coherence import roc_summary


def test_block_ids_tile_the_grid():
    ids = bb.block_ids((5, 5), 2)
    assert ids[0, 0] == ids[1, 1] == 0
    assert ids[0, 2] == 1
    assert ids[4, 4] == 8
    assert np.unique(ids).size == 9


def test_weighted_scores_match_the_unweighted_summary():
    rng = np.random.default_rng(3)
    pos = np.round(rng.normal(0.6, 0.2, 800), 2)
    neg = np.round(rng.normal(0.3, 0.2, 5000), 2)
    auc, recall = bb.weighted_scores(pos, np.ones(pos.size), np.sort(neg), np.ones(neg.size), 0.01)
    ref = roc_summary(pos, neg, false_alarm_rates=(0.01,))
    assert abs(auc - ref["auc"]) < 1e-4
    assert abs(recall - ref["operating_points"][0]["recall"]) < 0.02


def test_weights_count_cells_more_than_once():
    neg = np.arange(100.0)
    w = np.ones(100)
    assert bb.weighted_threshold(neg, w, 0.1) == 89.0
    w[:50] = 0
    assert bb.weighted_threshold(neg, w, 0.1) == 94.0


def test_bigger_blocks_widen_intervals_when_cells_cluster():
    rng = np.random.default_rng(4)
    shape = (120, 120)
    # Clearings come in 10 x 10 patches whose strength varies patch to patch.
    patch = bb.block_ids(shape, 10)
    strength = rng.uniform(0.0, 1.0, patch.max() + 1)[patch]
    cleared = np.zeros(shape, bool)
    cleared[:, :30] = True
    stable = ~cleared
    score = rng.normal(0.0, 1.0, shape) + np.where(cleared, 3 * strength, 0.0)
    scores = {"a": score, "b": score + cleared * 0.5}
    narrow = bb.bootstrap(scores, cleared, stable, size=1, replicates=60)
    wide = bb.bootstrap(scores, cleared, stable, size=10, replicates=60)
    width = lambda r: r["a"]["recall at 1 %"][1] - r["a"]["recall at 1 %"][0]  # noqa: E731
    assert width(wide) > 2 * width(narrow)
    gain = wide["b minus a, recall"]
    assert gain[0] > 0
    assert narrow["blocks"] == 120 * 120 and wide["blocks"] == 144

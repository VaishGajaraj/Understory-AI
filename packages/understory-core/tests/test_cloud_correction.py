"""Offline tests for the correction to dropped cloud-hidden labels; no network."""

from __future__ import annotations

import numpy as np
from understory_core import cloud_correction as cc


def _world(rng: np.random.Generator):
    stable = rng.normal(0, 1, (6, 40_000))
    cleared = rng.normal(4, 1, (6, 2_000))
    clean = rng.normal(0, 1, (6, 25_000))
    standing = np.concatenate([rng.normal(0, 1, (6, 24_250)), rng.normal(4, 1, (6, 750))], 1)
    signals = np.concatenate([stable, cleared, clean, standing], axis=1)
    edges = np.cumsum([0, 40_000, 2_000, 25_000, 25_000])
    groups = {"stable": np.arange(edges[0], edges[1]), "cleared": np.arange(edges[1], edges[2])}
    pools = {
        cc.CLEAN: np.arange(edges[2], edges[3]),
        cc.UNCHECKED: np.arange(edges[3], edges[4]),
    }
    visible = np.zeros(signals.shape[1], bool)
    visible[edges[1] : edges[2]] = True
    visible[edges[4] - 750 : edges[4]] = True
    return signals, groups, pools, visible


def test_correction_pulls_false_alarms_back_toward_the_target():
    rng = np.random.default_rng(5)
    signals, groups, pools, visible = _world(rng)
    results = [cc.trial(signals, groups, pools, visible, rng) for _ in range(6)]
    clean = cc.summarize(results, 0.001, cc.CLEAN)
    dropped_name, corrected_name = cc.design_names("half")
    dropped = cc.summarize(results, 0.001, dropped_name)
    corrected = cc.summarize(results, 0.001, corrected_name)
    error = {
        k: abs(np.log(v["median false alarms"] / 0.001))
        for k, v in {"dropped": dropped, "corrected": corrected}.items()
    }
    assert error["corrected"] < error["dropped"]
    assert corrected["mean recall"] > 0.7 * clean["mean recall"]


def test_no_cloud_leaves_the_rate_alone():
    rng = np.random.default_rng(2)
    scores = rng.normal(0, 1, 16_000)
    sample = np.arange(16_000)
    cleared = scores > 3.0
    hidden = np.zeros(16_000, bool)
    kept, rate = cc.check_with_cloud(sample, scores, cleared, hidden, 0.001, 64)
    assert kept.size == 16_000 - cleared.sum()
    assert abs(rate - 0.001) < 1e-12


def test_hidden_cells_are_dropped_and_lower_the_rate():
    rng = np.random.default_rng(3)
    scores = rng.normal(0, 1, 16_000)
    sample = np.arange(16_000)
    cleared = np.zeros(16_000, bool)
    hidden = rng.random(16_000) < 0.5
    kept, rate = cc.check_with_cloud(sample, scores, cleared, hidden, 0.001, 64)
    top = np.argsort(-scores, kind="stable")[:1024]
    assert kept.size == 16_000 - hidden[top].sum()
    # Half the top is gone, so each seen cell stands for two: the rate halves.
    assert 4.5e-4 < rate < 5.5e-4


def test_summarize_with_no_draws_is_empty():
    assert cc.summarize([], 0.01, cc.CLEAN) == {}

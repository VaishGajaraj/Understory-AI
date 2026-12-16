"""Offline tests for the labelled-sample trials; no network."""

from __future__ import annotations

import numpy as np
from understory_core import label_budget as lb
from understory_core.season_watch import stable_rank


def test_sample_scores_match_stable_rank():
    rng = np.random.default_rng(0)
    signals = rng.normal(size=(2, 500))
    sample = np.arange(0, 500, 5)
    mask = np.zeros(500, bool)
    mask[sample] = True
    expected = np.maximum(stable_rank(signals[0], mask), stable_rank(signals[1], mask))
    np.testing.assert_allclose(lb.sample_scores(signals, sample), expected)


def test_summarize():
    results = [{0.01: (0.01, 0.5)}, {0.01: (0.03, 0.7)}, {0.01: (0.004, 0.3)}]
    s = lb.summarize(results, 0.01)
    assert s["draws within a factor of two"] == round(1 / 3, 3)
    assert s["median false alarms"] == 0.01
    assert s["mean recall"] == 0.5


def test_more_labels_hold_a_strict_rate_more_often():
    rng = np.random.default_rng(4)
    n_stable, n_cleared = 60_000, 2_000
    stable = rng.normal(0, 1, (6, n_stable))
    cleared = rng.normal(3, 1, (6, n_cleared))
    signals = np.concatenate([stable, cleared], axis=1)
    is_stable = np.zeros(n_stable + n_cleared, bool)
    is_stable[:n_stable] = True
    rows = lb.label_trials(signals, is_stable, sizes=(250, 8_000), rates=(0.001,), draws=40)
    small, large = rows
    assert small["labelled cells"] == 250 and large["labelled cells"] == 8_000
    for design in lb.DESIGNS:
        assert (
            large[design]["draws within a factor of two"]
            > small[design]["draws within a factor of two"]
        )
    assert large["split"]["draws within a factor of two"] >= 0.8

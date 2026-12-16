"""Offline tests for line reading; no network."""

from __future__ import annotations

import numpy as np
from understory_core import line_reading as lr
from understory_core import public_coherence as pc


def test_shift_moves_values_and_pads_with_nan():
    a = np.arange(9, dtype=np.float32).reshape(3, 3)
    out = lr._shift(a, 0, 1)
    assert out[0, 0] == 1 and out[1, 1] == 5
    assert np.isnan(out[:, 2]).all()


def test_line_score_lifts_a_faint_line_more_than_noise():
    rng = np.random.default_rng(0)
    layer = rng.normal(0.05, 0.02, (80, 80)).astype(np.float32)
    layer[40, :] += 0.03  # a faint east-west line
    scores = lr.line_scores(layer)
    on, off = scores["line5"][40, 5:-5], scores["line5"][20, 5:-5]
    assert (on - off).mean() > 0.025
    assert scores["line5"][20, 5:-5].std() < layer[20, 5:-5].std()


def test_line_score_stays_nan_where_the_cell_is_nan():
    layer = np.full((10, 10), 0.1, dtype=np.float32)
    layer[5, 5] = np.nan
    scores = lr.line_scores(layer)
    assert np.isnan(scores["line5"][5, 5]) and np.isnan(scores["box3"][5, 5])
    assert np.isfinite(scores["line5"][5, 6])


def _hansen(share: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "treecover2000": np.full(share.shape, 90.0),
        pc.CLEARING: share,
        "loss-any": share.copy(),
    }


def test_shape_masks_tell_a_line_from_an_edge():
    share = np.zeros((9, 9), dtype=np.float32)
    share[2, 1:8] = 0.1  # a thin line of partial loss
    share[6, 3:6] = 0.2
    share[7, 3:6] = 1.0  # a clearing with a partial edge above it
    masks = lr.shape_masks(_hansen(share))
    assert masks["partial-linear"][2, 4]
    assert not masks["partial-linear"][2, 1]  # line end: loss on one side only
    assert masks["partial-edge"][6, 4]
    assert masks["mostly-cleared"][7, 4]
    assert not masks["partial-linear"][6, 4]


def test_recall_at_rate_counts_ties_in_proportion():
    neg = np.array([0.0] * 90 + [0.1] * 10)  # 10% of negatives tie at 0.1
    pos = np.array([0.1] * 50 + [0.2] * 50)
    threshold, recall = lr.recall_at_rate(pos, neg, 0.05)
    assert threshold == 0.1
    assert abs(recall - (0.5 + 0.5 * 0.5)) < 1e-9


def test_compare_scores_holds_every_score_to_the_same_false_alarm_rate():
    rng = np.random.default_rng(1)
    layer = np.round(rng.normal(0.05, 0.02, (120, 120)), 2).astype(np.float32)
    positives = np.zeros(layer.shape, bool)
    positives[60, 10:110] = True
    layer[positives] += 0.03
    stable = ~positives
    out = lr.compare_scores(layer, stable, {"partial-linear": positives}, false_alarm_rate=0.01)
    recall = {k: v["partial-linear"]["recall"] for k, v in out["scores"].items()}
    assert recall["line5"] > recall["cell"]


def test_pooled_recall_weights_sites_by_cells():
    rows = [
        {"scores": {"cell": {"partial-linear": {"n": 100, "recall": 0.1}}}},
        {"scores": {"cell": {"partial-linear": {"n": 300, "recall": 0.3}}}},
    ]
    pooled = lr.pooled_recall(rows)
    assert pooled["cell"]["partial-linear"] == {"n": 400, "recall": 0.25}
    assert pooled["box3"]["partial-linear"]["recall"] is None

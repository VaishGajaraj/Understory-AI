import numpy as np
from understory_core.optical_labels import MIN_CELLS, optical_labels, scores


def test_optical_labels_need_green_before_and_bare_after():
    bare = np.zeros((12, 4), np.int32)
    veg = np.zeros((12, 4), np.int32)
    veg[2] = [1, 1, 0, 1]  # March: three cells green
    bare[8] = [2, 0, 2, 1]  # September
    veg[8] = [0, 2, 0, 0]
    clearing, stable = optical_labels(bare, veg, [2, 8], np.ones(4, bool))
    assert clearing.tolist() == [True, False, False, False]  # cell 3: one look after is too few
    assert stable.tolist() == [False, True, False, False]


def test_optical_labels_need_a_quiet_month_in_each_half():
    bare = np.ones((12, 2), np.int32)
    veg = np.ones((12, 2), np.int32)
    clearing, stable = optical_labels(bare, veg, [1, 2], np.ones(2, bool))
    assert not clearing.any() and not stable.any()


def test_scores_hold_back_small_counts():
    n = MIN_CELLS
    alerts = np.r_[np.ones(2 * n, bool), np.zeros(n, bool)]
    pos = np.r_[np.ones(n, bool), np.zeros(n, bool), np.ones(n, bool)]
    neg = np.r_[np.zeros(n, bool), np.ones(n, bool), np.zeros(n, bool)]
    s = scores(alerts, pos, neg)
    assert s["precision"] == 0.5 and s["recall"] == 0.5
    assert scores(alerts, pos, np.zeros(3 * n, bool))["precision"] is None

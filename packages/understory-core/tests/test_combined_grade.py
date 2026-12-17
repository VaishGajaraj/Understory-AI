import numpy as np
from understory_core.combined_grade import MIN_CELLS, combine, scores, site_ranks


def test_site_ranks_run_from_low_to_high_with_ties_in_the_middle():
    assert site_ranks(np.array([1.0, 3.0, 2.0, 2.0])).tolist() == [0.125, 0.875, 0.5, 0.5]


def test_combine_averages_the_two_ranks_and_leaves_other_cells_empty():
    tau = np.array([1.0, 2.0, 9.0])
    share = np.array([0.5, 0.0, 9.0])
    out = combine(tau, share, np.array([True, True, False]))
    assert out[:2].tolist() == [0.5, 0.5] and np.isnan(out[2])


def test_scores_need_enough_of_each_kind():
    n = MIN_CELLS
    value = np.r_[np.full(n, 2.0), np.full(n, 1.0)]
    cleared = np.r_[np.ones(n, bool), np.zeros(n, bool)]
    out = scores({"g": value}, np.ones(2 * n, bool), ~cleared, cleared)
    assert out["AUC, g"] == 1.0
    cells = np.ones(2 * n, bool)
    cells[0] = False
    assert scores({"g": value}, cells, ~cleared, cleared)["AUC, g"] is None

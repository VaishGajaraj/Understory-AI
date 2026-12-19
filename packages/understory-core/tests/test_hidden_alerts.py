import numpy as np
from understory_core.hidden_alerts import MIN_CELLS, graded_auc, share_on_clearing, split


def test_share_on_clearing_counts_only_labelled_alerts():
    cells = np.array([True, True, True, False])
    stable = np.array([True, False, False, True])
    cleared = np.array([False, True, False, False])
    s = share_on_clearing(cells, stable, cleared)
    # two labelled alerts are too few for a share to be reported
    assert s == {"alerts on 2020 clearing": 1, "false alarms": 1, "share on 2020 clearing": None}
    n = MIN_CELLS
    big = share_on_clearing(
        np.ones(2 * n, bool),
        np.r_[np.ones(n, bool), np.zeros(n, bool)],
        np.r_[np.zeros(n, bool), np.ones(n, bool)],
    )
    assert big["share on 2020 clearing"] == 0.5


def test_graded_auc_needs_enough_of_each_kind():
    n = MIN_CELLS
    value = np.r_[np.full(n, 2.0), np.full(n, 1.0)]
    cleared = np.r_[np.ones(n, bool), np.zeros(n, bool)]
    stable = ~cleared
    cells = np.ones(2 * n, bool)
    assert graded_auc(value, cells, stable, cleared) == 1.0
    cells[0] = False
    assert graded_auc(value, cells, stable, cleared) is None


def test_split_separates_hidden_from_visible_and_fall():
    first = np.array([2, 2, 0, -1])
    wait = np.array([-1, 1, -1, -1])
    value = np.ones(4)
    cleared = np.array([True, False, True, True])
    stable = ~cleared
    s = split(first, wait, value, stable, cleared)
    assert s["hidden alerts"]["alerts on 2020 clearing"] == 2
    assert s["visible alerts"]["false alarms"] == 1
    assert s["hidden fall alerts"]["alerts on 2020 clearing"] == 1
    assert s["all alerts"]["share on 2020 clearing"] is None  # three alerts: too few

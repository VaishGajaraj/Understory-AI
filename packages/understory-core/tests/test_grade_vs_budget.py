import numpy as np
from understory_core.grade_vs_budget import high_grade, scores


def test_high_grade_keeps_alerts_at_or_above_the_median():
    tau = np.array([1.0, 2.0, 3.0, 4.0, np.nan, 9.0])
    alerts = np.array([True, True, True, True, True, False])
    assert high_grade(tau, alerts).tolist() == [False, False, True, True, False, False]


def test_high_grade_with_no_known_tau_keeps_nothing():
    assert not high_grade(np.full(3, np.nan), np.ones(3, bool)).any()


def test_scores_count_found_clearing_against_all_forest_clearing():
    forest = np.ones(6, bool)
    cleared = np.array([1, 1, 1, 1, 0, 0], bool)
    stable = ~cleared
    flags = np.array([1, 0, 0, 0, 1, 0], bool)
    s = scores(flags, forest, stable, cleared)
    assert s == {"alerts": 2, "share of 2020 clearing found": 0.25, "real share": 0.5}

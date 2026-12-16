"""Code checks for the decay-fit alert grade (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.decay_grade import alert_season_values, auc, grades


def test_auc_counts_ties_half_and_skips_missing() -> None:
    assert auc(np.array([3.0, 4.0]), np.array([1.0, 2.0])) == 1.0
    assert auc(np.array([1.0]), np.array([2.0])) == 0.0
    assert auc(np.array([2.0]), np.array([2.0])) == 0.5
    assert auc(np.array([np.nan]), np.array([1.0])) is None


def test_alert_season_values_reads_the_season_first_raised() -> None:
    first = np.array([0, 1, 2, -1])
    spring = np.array([10.0, 11.0, 12.0, 13.0])
    summer = np.array([20.0, 21.0, 22.0, 23.0])
    out = alert_season_values(first, [spring, summer, None])
    assert out[:2].tolist() == [10.0, 21.0]
    # A fall layer that is missing, and a cell never flagged, stay empty.
    assert np.isnan(out[2]) and np.isnan(out[3])


def test_grades_split_alerts_at_the_median() -> None:
    value = np.array([1.0, 2.0, 3.0, 4.0, 9.0])
    alerts = np.array([True, True, True, True, False])
    stable = np.array([True, True, False, False, True])
    cleared = ~stable
    g = grades(value, alerts, stable, cleared)
    assert g["median"] == 2.5
    assert g["share of alerts on 2020 clearing, high grade"] == 1.0
    assert g["share of alerts on 2020 clearing, low grade"] == 0.0
    assert g["share of found clearings in the high grade"] == 1.0
    assert g["share of false alarms in the high grade"] == 0.0

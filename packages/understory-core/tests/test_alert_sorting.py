"""Offline tests for sorting alerts into new and old open land; no network."""

from __future__ import annotations

import numpy as np
from understory_core import alert_sorting as als


def test_robust_scores_centre_on_stable_forest():
    layer = np.array([[1.0, 2.0, 3.0, 4.0, 5.0, 10.0]])
    stable = np.array([[True, True, True, True, True, False]])
    scores = als.robust_scores(layer, stable)
    assert scores[0, 2] == 0.0  # the stable median
    assert scores[0, 5] == 3.5  # (10 - 3) / (4 - 2)


def test_fit_separates_a_shifted_class():
    rng = np.random.default_rng(1)
    old = rng.normal(0, 1, (500, 3))
    new = rng.normal(0, 1, (500, 3)) + np.array([2.0, 0, 0])
    x = np.vstack([new, old])
    y = np.r_[np.ones(500, bool), np.zeros(500, bool)]
    coef = als.fit(x, y)
    score = als.predict(coef, x)
    out = als.sorted_alerts(score, y, score, y, ~y)
    assert out is not None
    assert out["AUC, 2020 loss vs old open land"] > 0.9
    assert abs(out["alerts on 2020 loss kept"] - als.KEEP_TRUE) < 0.01
    assert out["share of alerts on 2020 loss, kept"] > out["share of alerts on 2020 loss, before"]


def test_sorted_alerts_needs_enough_of_each_class():
    score = np.arange(10.0)
    new = np.zeros(10, bool)
    new[:5] = True
    assert als.sorted_alerts(score, new, score, new, ~new) is None


def test_winter_rule_compared_at_the_same_share_kept():
    score = np.linspace(0, 1, 400)
    new = score > 0.5  # the fitted score sorts perfectly
    winter = np.zeros(400, bool)
    winter[::2] = True  # the rule drops every other alert, new or old
    out = als.sorted_alerts(score, new, score, new, ~new, winter)
    assert out is not None
    same = out["at the winter rule's share of alerts on 2020 loss kept"]
    assert same["alerts on 2020 loss kept"] == 0.5
    assert same["share of alerts on 2020 loss, winter rule"] == 0.5
    assert same["share of alerts on 2020 loss, fitted score"] == 1.0

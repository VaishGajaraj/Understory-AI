"""Offline tests for the forecast budget of the self-set watch; no network."""

from __future__ import annotations

import numpy as np
from understory_core import forecast_budget as fb
from understory_core.public_coherence import SITES
from understory_core.sequential_calibration import score
from understory_core.two_signal_sequential import sequential_flags
from understory_core.two_signal_watch import GROWING


def test_clearing_share_counts_only_watchable_forest():
    treecover = np.array([[80.0, 80.0, 80.0, 20.0]])
    before = np.array([[0.0, 0.0, 0.5, 0.0]])
    during = np.array([[0.6, 0.1, 0.9, 0.9]])
    # Two forest cells (the third lost half before, the fourth is not forest).
    assert fb.clearing_share(treecover, before, during) == 0.5


def test_clearing_share_of_no_forest_is_zero():
    assert fb.clearing_share(np.zeros((2, 2)), np.zeros((2, 2)), np.ones((2, 2))) == 0.0


def test_budgets():
    b = fb.budgets(0.001, 0.02, 0.03)
    assert b["target alone"] == 0.001
    assert b["target plus last year's clearing"] == 0.021
    assert b["target plus this year's clearing"] == 0.031


def test_adding_the_clearing_share_restores_recall():
    rng = np.random.default_rng(3)
    shape = (200, 200)
    cleared = np.zeros(shape, bool)
    cleared[:, :8] = True  # 4 % of the forest
    forest = np.ones(shape, bool)
    stable = ~cleared
    signals = {
        "coherence": {s: rng.normal(0, 1, shape) + 4 * cleared for s in GROWING},
        "vh-drop": {s: rng.normal(0, 1, shape) + 4 * cleared for s in GROWING},
    }

    def run(rate: float) -> dict[str, float]:
        return score(sequential_flags(signals, forest, rate=rate), stable, cleared)[
            "both cleaned-watch"
        ]

    alone = run(0.001)
    raised = run(0.001 + 0.04)
    assert alone["recall"] < 0.05
    assert raised["recall"] > 0.8
    assert raised["false_alarm"] < 0.01


def test_this_years_share_uses_the_forecast_rule(monkeypatch):
    """2020's share is read with 2019's rule, not from the stricter recall labels.

    The recall labels drop a 2020 clearing that lost more in a later year;
    the forecast rule cannot know later loss, so 2020's share must not either.
    """
    forest = np.ones((1, 4), bool)
    cleared = np.array([[True, False, False, False]])  # only one cell has no later loss
    inputs = {"forest": forest, "stable": ~forest, "cleared": cleared, "signals": None}
    monkeypatch.setattr(fb, "site_signals", lambda site: inputs)
    years = []

    def share(site, year=19):
        years.append(year)
        return {19: 0.02, 20: 0.03}[year]  # Hansen codes for 2019 and 2020

    monkeypatch.setattr(fb, "read_forecast_share", share)
    monkeypatch.setattr(fb, "sequential_flags", lambda *a, **k: None)
    monkeypatch.setattr(
        fb, "score", lambda *a, **k: {fb.WATCH: {"false_alarm": 0.0, "recall": 0.0}}
    )

    site = SITES["amazon-para"]  # only its name is read; the readers above are replaced
    out = fb.site_forecast_budget(site, targets=(0.01,))
    assert sorted(years) == [19, 20]
    assert out["share of forest cleared in 2019"] == 0.02
    assert out["share of forest cleared in 2020"] == 0.03  # not cleared[forest].mean() == 0.25
    oracle = [r for r in out["rows"] if r["budget"] == "target plus this year's clearing"]
    assert oracle[0]["yearly budget"] == 0.04

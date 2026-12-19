"""Offline tests for year-end scoring with the optical dating lag; no network."""

from __future__ import annotations

import numpy as np
from understory_core import dating_lag as dl


def test_classify_puts_each_cell_in_its_latest_loss_class():
    first = np.array([2, 0, -1, -1, -1, 2])
    cut_next = np.array([True, True, False, False, False, False])
    cut_later = np.array([False, False, True, False, False, False])
    any_later = np.array([True, True, True, True, False, False])
    got = [dl.CLASSES[i] for i in dl.classify(first, cut_next, cut_later, any_later)]
    assert got == [
        "cut next year, first flagged in the fall",
        "cut next year, first flagged earlier",
        "cut two or three years on",
        "partly lost later",
        "no loss through 2023",
        "no loss through 2023",
    ]


def test_lag_rule_removes_only_fall_alerts_on_next_year_loss():
    standing = np.ones(1000, bool)
    standing[:100] = False
    cleared = ~standing
    flagged = np.zeros(1000, bool)
    flagged[:50] = True  # half the clearings found
    flagged[100:120] = True  # 20 alarms on standing forest
    classes = np.full(1000, 4, np.int8)
    classes[100:110] = 0  # ten of them fall alerts on next year's loss
    out = dl.lag_score(flagged, classes, standing, cleared, rate=0.01)
    assert out["false alarms"] == 20
    assert out["false alarms, times the target"] == round(20 / 900 / 0.01, 3)
    # The 10 lagged alarms become hits: they leave the negatives too.
    assert out["with the lag rule, times the target"] == round(10 / 890 / 0.01, 3)
    assert out["hits added per 100"] == 20.0
    assert out["share of false alarms"]["cut next year, first flagged in the fall"] == 0.5


def test_lag_score_with_no_alarms_reports_counts_only():
    standing = np.ones(4, bool)
    out = dl.lag_score(np.zeros(4, bool), np.zeros(4, np.int8), standing, ~standing, 0.01)
    assert out == {"standing forest cells": 4, "false alarms": 0, "hits": 0}


def test_a_cell_cut_only_across_both_periods_is_its_own_class():
    from understory_core.dating_lag import CLASSES, classify

    first = np.array([0, 0, 0])
    cut_next = np.array([False, False, True])
    cut_later = np.array([False, False, False])
    any_later = np.array([True, True, True])
    split = np.array([True, False, False])
    out = classify(first, cut_next, cut_later, any_later, split)
    assert CLASSES[out[0]] == "cut by 2023, split across years"
    assert CLASSES[out[1]] == "partly lost later"
    assert CLASSES[out[2]].startswith("cut next year")


def test_the_lag_rule_rate_is_none_when_every_standing_cell_is_lagged():
    from understory_core.dating_lag import CLASSES, lag_score

    flagged = np.array([True, True, True])
    classes = np.full(3, CLASSES.index("cut next year, first flagged in the fall"))
    standing = np.array([True, True, True])
    cleared = np.array([False, False, False])
    out = lag_score(flagged, classes, standing, cleared, 0.01)
    assert out["with the lag rule, times the target"] is None


def test_whitepaper_table_matches_the_committed_results():
    import json
    from pathlib import Path

    from understory_core.dating_lag import TABLE_END, TABLE_START, render_table

    root = Path(__file__).resolve().parents[3]
    rows = json.loads((root / "results/public-coherence/dating-lag.json").read_text())["sites"]
    doc = (root / "docs/WHITEPAPER.md").read_text()
    inside = doc[doc.index(TABLE_START) + len(TABLE_START) : doc.index(TABLE_END)].strip()
    assert inside == render_table(rows)

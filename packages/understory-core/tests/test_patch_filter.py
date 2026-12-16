"""Offline tests for the minimum patch size filter; no network."""

from __future__ import annotations

import numpy as np
from understory_core import patch_filter as pf


def test_keep_groups_drops_lone_cells_and_counts_diagonals():
    flagged = np.array(
        [
            [1, 0, 0, 0, 1],
            [0, 0, 0, 1, 0],
            [1, 1, 0, 0, 0],
            [1, 1, 0, 0, 0],
        ],
        bool,
    )
    assert pf.keep_groups(flagged, 1).sum() == 7
    # the top-right pair touches diagonally, so it is one group of two
    assert pf.keep_groups(flagged, 2).tolist() == [
        [False, False, False, False, True],
        [False, False, False, True, False],
        [True, True, False, False, False],
        [True, True, False, False, False],
    ]
    assert pf.keep_groups(flagged, 4).sum() == 4
    assert pf.keep_groups(flagged, 5).sum() == 0


def test_threshold_for_rate_lowers_threshold_when_grouping_removes_alarms():
    rng = np.random.default_rng(0)
    score = rng.random((60, 60)).astype(np.float32)
    stable = np.ones(score.shape, bool)
    plain = float(np.quantile(score[stable], 0.99))
    matched = pf.threshold_for_rate(score, stable, 2, 0.01)
    assert matched < plain
    assert pf.false_alarms(score, stable, matched, 2) <= 0.01
    # with no grouping the matched threshold is the plain one
    assert abs(pf.threshold_for_rate(score, stable, 1, 0.01) - plain) < 1e-3


def test_grouped_row_reports_found_and_share_on_loss():
    score = np.zeros((4, 4), np.float32)
    score[0:2, 0:2] = 1.0  # a 2x2 clearing
    score[3, 3] = 1.0  # a lone false alarm on stable forest
    cleared = np.zeros((4, 4), bool)
    cleared[0:2, 0:2] = True
    stable = ~cleared
    row = pf.grouped_row(
        score, 0.5, 2, stable=stable, cleared=cleared, touches=cleared, valid=np.ones((4, 4), bool)
    )
    assert row == {
        "2020 clearings found": 1.0,
        "false alarms on stable forest": 0.0,
        "alerts": 4,
        "share of alerts on 2020 loss": 1.0,
    }

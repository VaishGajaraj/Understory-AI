"""Offline tests for the label-free choice of clean-up step; no network."""

from __future__ import annotations

import numpy as np
from understory_core import label_free_choice as lf


def test_lone_share_counts_isolated_top_cells():
    score = np.random.default_rng(0).uniform(0, 1, size=(30, 30))
    score[0, 0] = 9.0  # lone
    score[10:12, 10:14] = 9.0  # a block of eight; with the lone cell, the top 1 %
    forest = np.ones(score.shape, bool)
    assert lf.lone_share(score, forest) == round(1 / 9, 4)
    assert lf.lone_share(score, np.zeros(score.shape, bool)) is None


def test_pick_and_leave_one_out():
    assert lf.pick(0.4, 0.3) == "ring at 95 %"
    assert lf.pick(0.1, 0.3) == "patch of 4"
    assert lf.pick(None, 0.3) == "patch of 4"
    ring_site = {"none": 0.4, "patch of 4": 0.35, "ring at 95 %": 0.5}
    patch_site = {"none": 0.4, "patch of 4": 0.5, "ring at 95 %": 0.3}
    halves = [
        {"site": "a", "half": "west", "lone": 0.45, "scores": ring_site},
        {"site": "b", "half": "west", "lone": 0.4, "scores": ring_site},
        {"site": "c", "half": "west", "lone": 0.1, "scores": patch_site},
        {"site": "d", "half": "west", "lone": 0.08, "scores": patch_site},
    ]
    rows = lf.leave_one_out(halves)
    assert [r["step"] for r in rows] == ["ring at 95 %", "ring at 95 %", "patch of 4", "patch of 4"]
    summary = lf.policies(halves, rows)
    assert summary["label-free rule"]["mean gain"] == 0.1
    assert summary["always the ring"]["worst"] == -0.1

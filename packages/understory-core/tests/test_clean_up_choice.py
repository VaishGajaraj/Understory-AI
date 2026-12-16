"""Offline tests for choosing a clean-up step on half a tile; no network."""

from __future__ import annotations

import numpy as np
from understory_core import clean_up_choice as cc


def test_trial_scores_the_step_chosen_on_the_other_half():
    chosen_on: dict[str, float | None] = {"none": 0.4, "patch of 4": 0.5, "ring at 95 %": 0.45}
    scored_on: dict[str, float | None] = {"none": 0.3, "patch of 4": 0.25, "ring at 95 %": 0.35}
    out = cc.trial(chosen_on, scored_on)
    assert out["chosen"] == "patch of 4"
    assert out["best here"] == "ring at 95 %"
    assert out["loss area found, chosen"] == 0.25
    assert out["gain over none"] == -0.05


def test_every_step_holds_the_false_alarm_rate():
    rng = np.random.default_rng(1)
    score = rng.normal(size=(150, 150))
    stable = np.ones(score.shape, bool)
    valid = np.ones(score.shape, bool)
    for step in cc.STEPS:
        assert cc.flag(step, score, stable, valid)[stable].mean() <= 0.0105

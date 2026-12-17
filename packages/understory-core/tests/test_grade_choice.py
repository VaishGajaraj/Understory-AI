import numpy as np
from understory_core.grade_choice import COMBINED, SCENE, choice_trial, choose


def test_choose_keeps_the_grade_that_sorts_better_and_defaults_to_the_scene():
    label = np.array([True, True, False, False])
    good = np.array([0.9, 0.8, 0.1, 0.2])
    bad = np.array([0.1, 0.8, 0.9, 0.2])
    assert choose(bad, good, label) == COMBINED
    assert choose(good, bad, label) == SCENE
    assert choose(bad, good, np.ones(4, bool)) == SCENE


def test_choice_trial_always_right_when_one_grade_is_perfect():
    label = np.r_[np.ones(50, bool), np.zeros(50, bool)]
    perfect = label.astype(float)
    noise = np.random.default_rng(1).random(100)
    full = {SCENE: 0.5, COMBINED: 1.0}
    out = choice_trial(noise, perfect, label, full, sizes=(20, 200), draws=20)
    assert out["20"]["share of draws keeping the better grade"] == 1.0
    assert out["20"]["mean loss in area under the curve"] == 0.0
    assert "200" not in out

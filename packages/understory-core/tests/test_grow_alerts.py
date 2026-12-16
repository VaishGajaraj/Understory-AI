"""Offline tests for growing alerts into touching cells; no network."""

from __future__ import annotations

import numpy as np
from understory_core import grow_alerts as ga


def test_grow_keeps_loose_cells_touching_a_seed():
    score = np.array(
        [
            [5.0, 2.0, 0.0, 2.0],
            [0.0, 2.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 2.0],
        ]
    )
    grown = ga.grow(score, seed=4.0, loose=1.0)
    expected = np.array(
        [
            [True, True, False, False],
            [False, True, False, False],
            [False, False, False, False],
        ]
    )
    assert (grown == expected).all()


def test_ring_keeps_only_direct_neighbours():
    score = np.array([[5.0, 2.0, 2.0, 2.0]])
    ring = ga.grow(score, seed=4.0, loose=1.0, mode="ring")
    assert ring.tolist() == [[True, True, False, False]]
    assert ga.grow(score, seed=4.0, loose=1.0).all()


def test_best_skips_variants_over_the_rate():
    variants = {
        "0.90": {"holds the rate": False, "loss area found": 0.9},
        "0.97": {"holds the rate": True, "loss area found": 0.5},
    }
    assert ga.best(variants) == ("0.97", variants["0.97"])
    assert ga.best({"0.90": variants["0.90"]}) is None


def test_seed_for_rate_holds_the_false_alarm_rate():
    rng = np.random.default_rng(0)
    score = rng.normal(size=(200, 200))
    stable = np.ones(score.shape, bool)
    seed = ga.seed_for_rate(score, stable, 0.95, 0.01)
    loose = float(np.quantile(score, 0.95))
    rate = ga.grow(score, seed, loose)[stable].mean()
    assert rate <= 0.01
    assert rate > 0.008


def test_scored_counts_partly_cleared_loss():
    flagged = np.array([[True, False, True]])
    share = np.array([[1.0, 0.2, 0.3]])
    out = ga.scored(
        flagged,
        stable=np.array([[False, True, False]]),
        cleared=np.array([[True, False, False]]),
        share=share,
        valid=np.ones((1, 3), bool),
    )
    assert out["false alarms"] == 0.0
    assert out["2020 clearings found"] == 1.0
    assert out["partly cleared loss flagged"] == 0.6

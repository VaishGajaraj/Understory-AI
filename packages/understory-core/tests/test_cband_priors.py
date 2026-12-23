"""Offline tests for fitting priors to the public C-band coherence; no network."""

from __future__ import annotations

import numpy as np
from understory_core import cband_priors as cp
from understory_core.priors import expected_estimate, fit_priors


def test_tree_cover_is_limited_to_stable_forest():
    worldcover = np.array([[10, 10], [40, 0]], dtype=np.uint8)
    stable = np.array([[True, False], [True, True]])
    masks = cp.class_masks(worldcover, stable)
    assert set(masks) == {"tree-cover", "cropland"}
    assert masks["tree-cover"].sum() == 1 and masks["tree-cover"][0, 0]


def test_forest_at_the_floor_fails_gate_4_and_keeps_the_prior():
    rng = np.random.default_rng(5)
    days = [6.0, 12.0, 24.0, 48.0]
    # Incoherent ground read with 324 looks sits near 0.05 at every interval.
    stack = np.abs(rng.normal(0.0, 0.035, (4, 60, 60))) + 0.02
    masks = {"tree-cover": np.ones((60, 60), bool)}
    priors = cp.fit(stack, days, masks, "test", looks=324)
    summary = cp.forest_summary(priors)
    assert summary["gate 4"] == "FAIL"
    assert summary["tau fitted"] is False
    assert summary["share of forest at the estimator floor, shortest pair"] > 0.9
    assert set(summary["median coherence by interval"]) == {"6", "12", "24", "48"}


def test_note_says_when_only_the_shortest_pairs_clear_the_floor():
    days = [6.0, 12.0, 24.0]
    stack = np.full((3, 60, 60), 0.03)
    stack[0] = 0.4
    priors = fit_priors(
        stack,
        {"tree-cover": np.ones((60, 60), bool)},
        temporal_baseline_days=days,
        b_perp_m=[0.0] * 3,
        looks=cp.LOOKS,
        version="test",
        source="test",
    )
    note = priors.fits[0].tau_note
    assert "rise above the estimator floor" in note and "not separable" in note


def test_a_slope_at_the_floor_is_not_reported_as_a_decay_time():
    rng = np.random.default_rng(6)
    days = [12.0, 24.0, 36.0, 48.0]
    # Forest a hair above the floor, drifting down by less than the noise.
    stack = np.stack(
        [np.abs(rng.normal(0.0, 0.035, (60, 60))) + 0.03 - 0.002 * i for i in range(4)]
    )
    priors = cp.fit(stack, days, {"tree-cover": np.ones((60, 60), bool)}, "test")
    summary = cp.forest_summary(priors)
    assert summary["gate 4"] == "FAIL"
    assert summary["tau fitted"] is False
    assert summary["tau (days)"] == 18.0
    assert "measures noise" in summary["note"]


def test_the_floor_is_no_higher_than_the_darkest_forest_measured():
    # Pará's stable forest averages 0.037 on 48-day pairs. A number of looks whose
    # zero-coherence reading is above that would call real readings impossible.
    assert expected_estimate(0.0, cp.LOOKS) < 0.0385
    assert expected_estimate(0.0, 324) > 0.049

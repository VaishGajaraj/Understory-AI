"""Code checks for the coherence floor study (not findings)."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core.coherence_floor import (
    floor_of,
    grouped_quantile,
    looks_from_zero_median,
    open_water,
    zero_coherence_median,
)
from understory_core.radiometry import simulate_zero_coherence_magnitudes


def test_grouped_quantile_interpolates_inside_a_storage_step() -> None:
    # Ten values at 0.03 and ten at 0.04: the median is the boundary, 0.035.
    v = np.array([0.03] * 10 + [0.04] * 10)
    assert grouped_quantile(v, 0.5) == pytest.approx(0.035)
    # All values at one step: the median is the middle of that step.
    assert grouped_quantile(np.full(8, 0.03), 0.5) == pytest.approx(0.03)
    assert grouped_quantile(np.array([np.nan]), 0.5) is None


def test_looks_round_trip_through_the_zero_coherence_median() -> None:
    for looks in (5.0, 50.0, 550.0, 1764.0):
        assert looks_from_zero_median(zero_coherence_median(looks)) == pytest.approx(looks)


def test_zero_coherence_median_matches_simulated_decorrelated_ground() -> None:
    # Simulated speckle checks the formula only; no result rests on it.
    draws = simulate_zero_coherence_magnitudes(25, 20000, seed=3)
    assert float(np.median(draws)) == pytest.approx(zero_coherence_median(25), rel=0.02)


def test_open_water_keeps_cells_well_away_from_shore() -> None:
    share = np.zeros((9, 9))
    share[1:8, 1:8] = 1.0
    kept = open_water(share, erode=2)
    assert kept.sum() == 9  # the 7x7 lake shrinks to its middle 3x3
    assert kept[4, 4] and not kept[2, 2]


def test_floor_of_reports_looks_and_refuses_thin_or_coherent_water() -> None:
    assert floor_of(np.full(10, 0.03))["status"] == "too little open water"
    ice = floor_of(np.full(2000, 0.4))
    assert ice["status"].startswith("water not decorrelated")
    water = floor_of(np.array([0.02] * 700 + [0.03] * 700 + [0.04] * 600))
    assert water["median"] == pytest.approx(0.0293, abs=1e-4)
    assert water["looks implied, values rounded"] > water["looks implied, values truncated"]


def test_pooled_floor_counts_the_site_seasons_it_pools() -> None:
    from understory_core.coherence_floor import pooled_floor

    floor = pooled_floor([np.full(600, 0.03), np.full(600, 0.03)])
    assert floor["site seasons pooled"] == 2
    assert floor["median"] == pytest.approx(0.03)
    assert pooled_floor([])["status"] == "too little open water"

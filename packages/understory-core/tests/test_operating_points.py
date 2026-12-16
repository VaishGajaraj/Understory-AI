"""Offline tests for the watch at stricter false-alarm rates; no network."""

from __future__ import annotations

import math

import numpy as np
from understory_core import operating_points as op
from understory_core.public_coherence import Site


def test_cell_area_shrinks_away_from_the_equator():
    equator = op.cell_area_km2(Site("e", 1, 0, "test"))
    north = op.cell_area_km2(Site("n", 61, 0, "test"))
    assert 0.0084 < equator < 0.0087
    assert math.isclose(north / equator, math.cos(math.radians(60.5)) / math.cos(math.radians(0.5)))


def test_stricter_rates_find_less_but_more_of_it_is_real():
    rng = np.random.default_rng(6)
    shape = (120, 120)
    cleared = np.zeros(shape, bool)
    cleared[:, :20] = True
    stable = ~cleared
    score = rng.normal(0.0, 1.0, shape) + 2.5 * cleared
    rows = op.operating_points(
        score, cleared, stable, cell_km2=0.01, rates=(0.01, 0.001), size=10, replicates=40
    )
    loose, strict = rows
    assert strict["recall"] < loose["recall"]
    assert strict["share of alerts on 2020 clearing"] > loose["share of alerts on 2020 clearing"]
    assert math.isclose(loose["stable forest flagged (km2)"], round(0.01 * stable.sum() * 0.01, 1))
    lo, hi = loose["recall range"]
    assert lo <= loose["recall"] <= hi + 0.01

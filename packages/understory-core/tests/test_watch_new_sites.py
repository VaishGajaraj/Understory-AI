"""Code checks for the new-site test of the watch (not findings)."""

from __future__ import annotations

from understory_core.decay_grade_new_sites import NEW_SITES as FIRST_NEW_SITES
from understory_core.public_coherence import SITES, hansen_tile
from understory_core.watch_new_sites import GRADE_PREDICTIONS, NEW_SITES


def test_sites_are_new_and_each_has_a_prediction() -> None:
    assert set(NEW_SITES) == set(GRADE_PREDICTIONS)
    used = {(s.lat_top, s.lon_left) for s in [*SITES.values(), *FIRST_NEW_SITES.values()]}
    assert not used & {(s.lat_top, s.lon_left) for s in NEW_SITES.values()}


def test_each_site_sits_inside_one_hansen_tile() -> None:
    for site in NEW_SITES.values():
        west, south, east, north = site.bounds
        assert hansen_tile(north - 1e-6, west + 1e-6) == hansen_tile(south + 1e-6, east - 1e-6)

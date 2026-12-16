"""Offline tests for the miss breakdown; no network."""

from __future__ import annotations

import numpy as np
from understory_core import miss_anatomy as ma


def test_patch_sizes_counts_diagonal_neighbours():
    mask = np.zeros((6, 6), bool)
    mask[0, 0] = mask[1, 1] = mask[2, 2] = True  # one diagonal patch of 3
    mask[5, 5] = True  # a lone cell
    sizes = ma.patch_sizes(mask)
    assert sizes[0, 0] == sizes[2, 2] == 3
    assert sizes[5, 5] == 1
    assert sizes[0, 5] == 0


def test_groups_and_breakdown_split_finds_by_part():
    rng = np.random.default_rng(0)
    shape = (100, 100)
    cleared = np.ones(shape, bool)
    cover = np.where(np.arange(100)[None, :] < 50, 10, 30).repeat(100, axis=0).astype(np.uint8)
    patches = np.full(shape, 200)
    share = rng.uniform(0.5, 1.0, shape)
    flagged = cover == 30  # only grassland is found
    parts = ma.groups(cover, patches, share)
    cover_rows = ma.breakdown(flagged, cleared, parts["land cover 2020"])
    assert cover_rows["tree-cover"] == {"n": 5000, "share of cleared": 0.5, "found": 0.0}
    assert cover_rows["grassland"]["found"] == 1.0
    assert "found" not in cover_rows["cropland"]  # too few cells to score
    patch_rows = ma.breakdown(flagged, cleared, parts["patch size"])
    assert patch_rows["100 cells and up"]["n"] == 10000
    assert set(ma.breakdown(flagged, cleared, parts["loss share"])) == {
        "0.5-0.75",
        "0.75-0.95",
        "0.95 and up",
    }


def test_open_before_baseline_is_near_the_rate_when_nothing_was_cut_yet():
    rng = np.random.default_rng(1)
    shape = (300, 300)
    cleared = rng.random(shape) < 0.05
    stable = ~cleared
    coherence = rng.normal(0.06, 0.02, shape)
    vh = rng.normal(-13.0, 0.8, shape)
    out = ma.open_before_baseline(coherence, vh, stable, cleared)
    assert out["coherence high"] < 0.03 and out["vh low"] < 0.03
    out = ma.open_before_baseline(coherence + 0.2 * cleared, vh, stable, cleared)
    assert out["coherence high"] > 0.9


def test_best_single_names_the_season_and_signal_that_finds_most():
    rng = np.random.default_rng(2)
    shape = (200, 200)
    cleared = rng.random(shape) < 0.03
    stable = ~cleared
    ranks = {
        "coherence summer": rng.random(shape),
        "vv-drop summer": np.where(cleared, 1.0, rng.random(shape) * 0.98),
    }
    out = ma.best_single(ranks, stable, cleared)
    assert out["score"] == "vv-drop summer" and out["found"] > 0.9


def test_still_tree_cover_splits_found_and_missed():
    shape = (40, 40)
    cleared = np.zeros(shape, bool)
    cleared[:20] = True
    stable = ~cleared
    cover2020 = np.full(shape, 10, np.uint8)
    cover2021 = cover2020.copy()
    flagged = np.zeros(shape, bool)
    flagged[:10] = True  # found half the loss
    cover2021[:10] = 30  # the found half became grassland
    rows = ma.still_tree_cover(flagged, cleared, stable, cover2020, cover2021)
    assert rows["loss, found"] == {"n": 400, "share": 0.0}
    assert rows["loss, missed"] == {"n": 400, "share": 1.0}
    assert rows["stable forest"]["share"] == 1.0


def test_still_tree_cover_withholds_small_parts():
    shape = (10, 10)
    cleared = np.ones(shape, bool)
    tree = np.full(shape, 10, np.uint8)
    rows = ma.still_tree_cover(np.zeros(shape, bool), cleared, ~cleared, tree, tree)
    assert rows["loss, missed"] == {"n": 100, "share": 1.0}
    assert rows["stable forest"] == {"n": 0}


def test_worldcover_url_picks_the_version_for_each_year():
    from understory_core.public_coherence import worldcover_url

    assert worldcover_url("N15W093").endswith(
        "/v100/2020/map/ESA_WorldCover_10m_2020_v100_N15W093_Map.tif"
    )
    assert worldcover_url("N15W093", 2021).endswith(
        "/v200/2021/map/ESA_WorldCover_10m_2021_v200_N15W093_Map.tif"
    )


def test_opened_early_flags_cells_open_in_winter_and_about_two_percent_of_stable():
    rng = np.random.default_rng(1)
    shape = (200, 200)
    stable = np.ones(shape, bool)
    stable[:20] = False  # cleared rows
    coherence = rng.normal(0.05, 0.01, shape)
    vh = rng.normal(-13.0, 0.5, shape)
    coherence[:10] += 0.2  # the first ten rows were opened before winter
    early = ma.opened_early(coherence, vh, stable)
    assert early[:10].all()
    assert 0.01 < early[stable].mean() < 0.03


def test_early_split_reports_controls_and_withholds_small_parts():
    shape = (50, 50)
    cleared = np.zeros(shape, bool)
    cleared[:20] = True
    stable = ~cleared
    early = np.zeros(shape, bool)
    early[:10] = True  # half the loss opened early
    flagged = np.zeros(shape, bool)
    flagged[10:20] = True  # the watch finds only the rest
    later = np.zeros(shape, bool)
    later[30:35] = True
    tiny = np.zeros(shape, bool)
    tiny[40, :3] = True
    out = ma.early_split(flagged, cleared, stable, early, {"later": later, "tiny": tiny})
    assert out["open share"] == 0.5
    assert out["found, open"] == 0.0
    assert out["found, not open"] == 1.0
    assert out["open share, later"] == 0.0
    assert "open share, tiny" not in out

"""Offline tests for the public-coherence analysis; no network."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core import public_coherence as pc


def test_tile_names_follow_each_product_convention():
    # Coherence: upper-left corner. WorldCover: lower-left of a 3-degree tile.
    # Hansen: upper-left of a 10-degree tile, digits before the hemisphere letter.
    assert pc.gssic_tile(-7, -56) == "S07W056"
    assert pc.gssic_tile(46, -124) == "N46W124"
    assert pc.worldcover_tile(-7.5, -55.5) == "S09W057"
    assert pc.worldcover_tile(37.5, -78.5) == "N36W081"
    assert pc.hansen_tile(-7.0 - 1e-6, -56 + 1e-6) == "00N_060W"
    assert pc.hansen_tile(46 - 1e-6, -124 + 1e-6) == "50N_130W"


def test_site_grid_matches_the_coherence_tile():
    site = pc.Site("x", -7, -56, "test")
    assert site.bounds == (-56, -8, -55, -7)
    assert site.transform.a == pytest.approx(1 / 1200)
    assert site.transform.c == -56 and site.transform.f == -7


def test_block_mode_takes_the_majority_class():
    fine = np.full((20, 20), 10, dtype=np.uint8)
    fine[:10, :10] = 30  # top-left block: all grassland
    fine[10:, 10:16] = 40  # bottom-right block: 60 cropland pixels beat 40 tree pixels
    out = pc.block_mode(fine, 2)
    assert out.tolist() == [[30, 10], [10, 40]]


def test_loss_histories_need_closed_forest_and_one_dominant_year():
    shape = (1, 5)
    hansen = {
        "treecover2000": np.array([[90, 90, 90, 40, 90]], dtype=np.float32),
        "loss-any": np.array([[0.0, 0.8, 0.8, 0.8, 0.8]], dtype=np.float32),
        "forest-cut-later": np.zeros(shape, dtype=np.float32),
        "cut-during-2020": np.array([[0, 0.8, 0.5, 0.8, 0]], dtype=np.float32),
        "cut-2016-2018": np.array([[0, 0, 0.3, 0, 0.8]], dtype=np.float32),
    }
    masks = pc.loss_history_masks(hansen)
    assert masks["stable-forest"].tolist() == [[True, False, False, False, False]]
    # Cell 2 mixes 2020 and 2016-18 loss, cell 3 was not closed forest.
    assert masks["cut-during-2020"].tolist() == [[False, True, False, False, False]]
    assert masks["cut-2016-2018"].tolist() == [[False, False, False, False, True]]


def test_summarize_reports_quartiles_mean_and_shares():
    values = np.array([0.05, 0.15, 0.25, 0.35, np.nan])
    out = pc.summarize(values, np.ones(5, dtype=bool), shares=True)
    assert out["n"] == 4
    assert out["mean"] == pytest.approx(0.2)
    assert out["share_above"] == {"0.1": 0.75, "0.2": 0.5, "0.3": 0.25}
    assert pc.summarize(values, np.zeros(5, dtype=bool)) == {"n": 0}


def test_fit_decay_recovers_known_parameters():
    t = list(pc.INTERVALS_DAYS)
    g = [(1 - 0.1) * np.exp(-d / 8.0) + 0.1 for d in t]
    fit = pc.fit_decay(t, g)
    assert fit["status"] == "ok"
    assert fit["rho_inf"] == pytest.approx(0.1, abs=1e-3)
    assert fit["tau_days"] == pytest.approx(8.0, rel=1e-3)
    assert pc.fit_decay(t, [float("nan")] * 6)["status"] == "too-few-intervals"


def _cell(mean: float, n: int = 1000) -> dict:
    return {"n": n, "mean": mean, "share_above": {"0.1": 0.0, "0.2": mean / 2, "0.3": 0.0}}


def test_clearing_contrast_subtracts_the_control_and_skips_thin_classes():
    def history(mean: float, n: int = 1000) -> dict:
        curve = {str(d): _cell(mean, n) for d in pc.INTERVALS_DAYS}
        return {"seasons": {s: {"coherence": curve} for s in pc.SEASONS}}

    result = {
        "groups": {
            "loss-history": {
                pc.CLEARING: history(0.2),
                pc.CONTROL: history(0.05),
            }
        }
    }
    contrast = pc.clearing_contrast(result)
    row = contrast["seasons"]["fall"]["12"]
    assert row["mean_difference"] == pytest.approx(0.15)
    result["groups"]["loss-history"][pc.CONTROL] = history(0.05, n=50)
    assert pc.clearing_contrast(result)["seasons"]["fall"] == {}
    assert pc.clearing_contrast({"groups": {}}) == {"status": "missing-class"}


def test_cli_rejects_unknown_sites(capsys):
    with pytest.raises(SystemExit):
        pc.main(["atlantis"])
    assert "unknown site" in capsys.readouterr().err


def test_roc_summary_scores_perfect_and_chance_separation():
    rng = np.random.default_rng(0)
    neg = rng.normal(0.0, 1.0, 5000)
    perfect = pc.roc_summary(neg + 100.0, neg)
    assert perfect["auc"] == pytest.approx(1.0)
    assert all(p["recall"] == 1.0 for p in perfect["operating_points"])
    chance = pc.roc_summary(rng.normal(0.0, 1.0, 5000), neg)
    assert chance["auc"] == pytest.approx(0.5, abs=0.03)
    first = chance["operating_points"][0]
    assert first["false_alarm_rate"] <= 0.0101
    assert first["recall"] == pytest.approx(0.01, abs=0.01)


def test_roc_summary_reports_ties_half_and_refuses_tiny_samples():
    flat = np.full(500, 0.04)
    assert pc.roc_summary(flat, flat)["auc"] == pytest.approx(0.5)
    assert pc.roc_summary(flat[:10], flat)["status"] == "too-few-cells"


def test_detection_scores_finds_a_gain_only_in_cleared_cells():
    shape = (40, 40)
    stable = np.zeros(shape, dtype=bool)
    stable[:20] = True
    cleared = np.zeros(shape, dtype=bool)
    cleared[20:] = True
    winter = np.full(shape, 0.05)
    fall = winter.copy()
    fall[cleared] = 0.25
    masks = {pc.STABLE: stable, pc.CLEARING: cleared}
    out = pc.detection_scores({"winter": winter, "fall": fall, "spring": None}, masks)
    assert set(out["seasons"]) == {"fall"}
    for score in ("level", "change"):
        assert out["seasons"]["fall"][score][pc.STABLE]["auc"] == pytest.approx(1.0)
    assert pc.detection_scores({"fall": fall}, {pc.STABLE: stable})["status"] == "missing-class"


def test_cell_area_shrinks_with_latitude():
    assert pc.cell_area_ha(0.0) == pytest.approx(0.858, abs=0.002)
    assert pc.cell_area_ha(60.0) == pytest.approx(pc.cell_area_ha(0.0) / 2, rel=1e-6)


def test_recall_by_loss_share_bins_cells_by_how_much_was_cleared():
    rng = np.random.default_rng(1)
    n = 3000
    share = np.concatenate([np.zeros(n), np.full(n, 0.2), np.full(n, 0.9)])[None, :]
    hansen = {
        "treecover2000": np.full(share.shape, 90.0),
        "loss-any": share.copy(),
        pc.CLEARING: share.copy(),
    }
    score = rng.normal(0.05, 0.01, share.shape)
    score[share >= 0.5] += 1.0  # big clearings stand out, small ones do not
    stable = share == 0
    out = pc.recall_by_loss_share(score, hansen, stable, cell_ha=0.8)
    point = out["operating_points"][0]
    assert point["false_alarm_rate"] <= 0.0101
    by_bin = {tuple(b["loss_share"]): b for b in point["bins"]}
    assert by_bin[(0.15, 0.3)]["recall"] < 0.05
    assert by_bin[(0.75, 1.0)]["recall"] == 1.0
    assert by_bin[(0.75, 1.0)]["median_cleared_ha"] == pytest.approx(0.72)
    assert "recall" not in by_bin[(0.3, 0.5)]  # no cells in that bin


def test_a_missing_layer_is_none_but_a_network_failure_raises(monkeypatch):
    """GDAL words a timeout like a 404 on open, so the archive is asked directly."""
    import understory_core.public_coherence as pc
    from rasterio.errors import RasterioIOError

    def gdal_open_failure(path):
        raise RasterioIOError(f"'{path}' does not exist in the file system")

    monkeypatch.setattr(pc.rasterio, "open", gdal_open_failure)
    monkeypatch.setattr(pc, "_is_absent", lambda url: True)
    assert pc.read_gssic(pc.SITES["amazon-para"], "fall", "COH06") is None
    monkeypatch.setattr(pc, "_is_absent", lambda url: False)
    with pytest.raises(RasterioIOError):
        pc.read_gssic(pc.SITES["amazon-para"], "fall", "COH12")


def test_absence_is_a_404_answer_not_an_unreachable_server(monkeypatch):
    import requests
    import understory_core.public_coherence as pc

    class Answer:
        def __init__(self, code):
            self.status_code = code

    monkeypatch.setattr(requests, "head", lambda url, **kw: Answer(404))
    assert pc._is_absent("https://example.invalid/x.tif")
    monkeypatch.setattr(requests, "head", lambda url, **kw: Answer(503))
    assert not pc._is_absent("https://example.invalid/x.tif")

    def unreachable(url, **kw):
        raise requests.ConnectionError("reset")

    monkeypatch.setattr(requests, "head", unreachable)
    assert not pc._is_absent("https://example.invalid/x.tif")

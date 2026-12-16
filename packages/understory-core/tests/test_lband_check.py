"""Tests for the L-band check. All rasters here are synthetic test inputs."""

from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pytest
import xarray as xr
from pyproj import Transformer
from understory_core import lband_check as lc
from understory_core.public_coherence import SITES, TILE_PX, Site

SITE = Site("test-site", 46, -124, "test forest")


def _utm_grid(spacing: float) -> tuple[np.ndarray, np.ndarray]:
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32610", always_xy=True)
    x0, y0 = to_utm.transform(-124.1, 46.05)
    x1, y1 = to_utm.transform(-122.9, 44.95)
    x = np.arange(x0, x1, spacing) + spacing / 2
    y = np.arange(y0, y1, -spacing) - spacing / 2
    return x, y


def test_site_aoi_is_the_tile():
    aoi = lc.site_aoi(SITES["oregon-coast-range"])
    ring = aoi["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1]
    assert {tuple(p) for p in ring} == {(-124, 45), (-123, 45), (-123, 46), (-124, 46)}


def test_upper_bound_scales_tau_by_wavelength_squared():
    assert abs(lc.TAU_SCALE - 18.39) < 0.01
    bound = lc.predicted_upper_bound({"status": "ok", "rho_inf": 0.05, "tau_days": 2.0})
    assert bound == pytest.approx(0.95 * np.exp(-12 / (lc.TAU_SCALE * 2.0)) + 0.05, abs=1e-4)
    assert lc.predicted_upper_bound({"status": "no-convergence"}) is None


def test_sampling_reads_the_value_under_each_cell():
    x, y = _utm_grid(80.0)
    # West half of the stack 0.2, east half 0.6, in projected metres.
    layer = np.where(x[None, :] < x.mean(), 0.2, 0.6).astype(np.float32)
    layer = np.broadcast_to(layer, (y.size, x.size))
    stack = np.stack([layer, layer + 0.1])
    out = lc.sample_on_site(stack, x, y, "EPSG:32610", SITE)
    assert out.shape == (2, TILE_PX, TILE_PX)
    assert np.isfinite(out).all()
    assert np.allclose(np.unique(out[0]), [0.2, 0.6])
    assert np.allclose(out[1] - out[0], 0.1, atol=1e-6)


def test_fine_postings_are_block_averaged_and_outside_is_nan():
    x, y = _utm_grid(20.0)
    rng = np.random.default_rng(0)
    layer = rng.uniform(0.0, 0.4, (1, y.size, x.size)).astype(np.float32)
    layer[:, :, : x.size // 2] = np.nan  # west half has no data
    out = lc.sample_on_site(layer, x, y, "EPSG:32610", SITE)
    east = out[0][:, -100:]
    assert np.isfinite(east).all()
    assert east.std() < 0.4 / np.sqrt(12) / 2  # 4 x 4 means are much smoother
    assert np.isnan(out[0][:, :100]).all()


def _fake_masks() -> dict[str, dict[str, np.ndarray]]:
    forest = np.zeros((TILE_PX, TILE_PX), bool)
    forest[:, :600] = True
    return {"loss-history": {"stable-forest": forest}, "land-cover": {"cropland": ~forest}}


def test_compare_pairs_reports_lband_beside_cband():
    samples = np.full((1, TILE_PX, TILE_PX), 0.5, np.float32)
    samples[0, :, :600] = 0.3
    cband = {
        "groups": {
            "loss-history": {
                "stable-forest": {
                    "seasons": {
                        "fall": {
                            "coherence": {"12": {"median": 0.05, "mean": 0.06}},
                            "class_fit": {"status": "ok", "rho_inf": 0.04, "tau_days": 2.4},
                        }
                    }
                }
            }
        }
    }
    pairs = lc.compare_pairs(samples, [datetime(2026, 11, 2)], _fake_masks(), cband)
    forest = pairs[0]["classes"]["stable-forest"]
    assert pairs[0]["season"] == "fall"
    assert forest["lband"]["median"] == pytest.approx(0.3)
    assert forest["lband_over_cband_median"] == 6.0
    assert forest["within_upper_bound"] is True
    assert "cband" not in pairs[0]["classes"]["cropland"]


def test_check_stack_end_to_end(tmp_path, monkeypatch):
    x, y = _utm_grid(80.0)
    values = np.full((2, y.size, x.size), 0.4, np.float32)
    times = np.array(["2026-11-02T12:00", "2026-11-14T12:00"], dtype="datetime64[ns]")
    ds = xr.Dataset(
        {"coherence": (("time", "y", "x"), values)},
        coords={"time": times, "y": y, "x": x},
        attrs={"crs": "EPSG:32610", "tier": "validated"},
    )
    store = tmp_path / "stack.zarr"
    ds.to_zarr(store)
    (tmp_path / "test-site.json").write_text(json.dumps({"groups": {}}))
    monkeypatch.setattr(lc, "site_masks", lambda site: _fake_masks())
    result = lc.check_stack(store, SITE, tmp_path)
    assert result["band"] == "L (NISAR GUNW)"
    assert result["stack"]["tier"] == "validated"
    assert [p["midpoint"][:10] for p in result["pairs"]] == ["2026-11-02", "2026-11-14"]
    assert result["pairs"][0]["classes"]["stable-forest"]["lband"]["median"] == pytest.approx(0.4)
    assert result["caveats"]


def test_check_stack_refuses_a_stack_off_the_tile(tmp_path, monkeypatch):
    x, y = _utm_grid(80.0)
    ds = xr.Dataset(
        {"coherence": (("time", "y", "x"), np.full((1, y.size, x.size), 0.4, np.float32))},
        coords={"time": np.array(["2026-11-02"], dtype="datetime64[ns]"), "y": y, "x": x + 5e5},
        attrs={"crs": "EPSG:32610"},
    )
    ds.to_zarr(tmp_path / "s.zarr")
    monkeypatch.setattr(lc, "site_masks", lambda site: _fake_masks())
    with pytest.raises(ValueError, match="does not overlap"):
        lc.check_stack(tmp_path / "s.zarr", SITE, tmp_path)

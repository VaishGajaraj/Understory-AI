"""OPERA DIST-ALERT reader: codes, names, masks, vectorization, tile merge."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box, mapping, shape
from understory_core.opera_dist import (
    DATE_EPOCH,
    AlertPolicy,
    alert_mask,
    alert_polygons,
    check_status_values,
    merge_across_tiles,
    parse_granule_name,
    read_dist_raster,
)

STEM = "OPERA_L3_DIST-ALERT-S1_T21MXN_20260611T000000Z_20260611T000000Z_S1_30_v1.0"
CRS = "EPSG:32721"
ORIGIN = (500_000.0, 9_225_000.0)


def write_layers(tmp: Path, status: np.ndarray, days: np.ndarray, stem: str = STEM):
    transform = from_origin(*ORIGIN, 30, 30)
    paths = []
    for layer, values, nodata in (
        ("GEN-DIST-STATUS", status.astype(np.uint8), 255),
        ("GEN-DIST-DATE", days.astype(np.int16), -1),
    ):
        path = tmp / f"{stem}_{layer}.tif"
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=values.shape[1],
            height=values.shape[0],
            count=1,
            dtype=values.dtype,
            crs=CRS,
            transform=transform,
            nodata=nodata,
        ) as dst:
            dst.write(values, 1)
        paths.append(path)
    return paths


def day(d: date) -> int:
    return (d - DATE_EPOCH).days


def test_parses_the_producer_file_name():
    name = parse_granule_name(f"{STEM}_GEN-DIST-STATUS.tif")
    assert (name.product, name.tile, name.layer) == ("S1", "21MXN", "GEN-DIST-STATUS")
    assert name.acquired == datetime(2026, 6, 11)
    with pytest.raises(ValueError, match="not an OPERA"):
        parse_granule_name("something_else.tif")


def test_unknown_status_codes_fail_loudly():
    check_status_values(np.array([0, 1, 6, 8, 255]), "ok")
    with pytest.raises(ValueError, match=r"\[9\]"):
        check_status_values(np.array([0, 9]), "revised")


def test_policy_selects_stage_and_confidence():
    status = np.array([[1, 2, 3, 4, 5, 6, 7, 8]])
    assert alert_mask(status, AlertPolicy()).tolist() == [
        [False, False, False, False, True, True, False, True]
    ]
    low_too = AlertPolicy(min_confidence="low", min_stage="confirmed", include_finished=False)
    assert alert_mask(status, low_too).tolist() == [
        [False, False, True, False, False, True, False, False]
    ]


def test_adjacent_pixels_with_distant_dates_are_two_events(tmp_path):
    status = np.zeros((20, 20), np.uint8)
    days = np.full((20, 20), -1, np.int16)
    status[5:15, 5:10] = 6
    days[5:15, 5:10] = day(date(2026, 3, 1))
    status[5:15, 10:15] = 6
    days[5:15, 10:15] = day(date(2026, 6, 1))
    raster = read_dist_raster(*write_layers(tmp_path, status, days))
    polygons = alert_polygons(raster, AlertPolicy())
    assert sorted(p.first_date for p in polygons) == [date(2026, 3, 1), date(2026, 6, 1)]
    assert all(p.n_pixels == 50 and p.area_ha == pytest.approx(4.5) for p in polygons)


def test_window_min_area_and_aoi_clip(tmp_path):
    status = np.zeros((20, 20), np.uint8)
    days = np.full((20, 20), -1, np.int16)
    status[2:12, 2:12] = 6
    days[2:12, 2:12] = day(date(2026, 3, 1))
    status[15, 15] = 6  # one pixel: 0.09 ha, below the 0.5 ha floor
    days[15, 15] = day(date(2026, 3, 1))
    raster = read_dist_raster(*write_layers(tmp_path, status, days))
    assert len(alert_polygons(raster, AlertPolicy())) == 1
    assert alert_polygons(raster, AlertPolicy(), window=(date(2026, 4, 1), date(2026, 5, 1))) == []
    whole = shape(alert_polygons(raster, AlertPolicy())[0].geometry)
    minx, miny, maxx, maxy = whole.bounds
    half = box(minx, miny, (minx + maxx) / 2, maxy)
    clipped_alert = alert_polygons(raster, AlertPolicy(), clip_to=half)[0]
    assert shape(clipped_alert.geometry).area == pytest.approx(whole.area / 2, rel=0.01)
    assert clipped_alert.area_ha == pytest.approx(4.5, rel=0.01)


def test_layers_on_different_grids_are_refused(tmp_path):
    status_path, date_path = write_layers(tmp_path, np.zeros((5, 5)), np.full((5, 5), -1))
    with rasterio.open(date_path, "r+") as dst:
        dst.transform = from_origin(ORIGIN[0] + 30, ORIGIN[1], 30, 30)
    with pytest.raises(ValueError, match="different grids"):
        read_dist_raster(status_path, date_path)


def test_same_alert_on_two_tiles_merges_once(tmp_path):
    status = np.zeros((10, 10), np.uint8)
    days = np.full((10, 10), -1, np.int16)
    status[2:8, 2:8] = 6
    days[2:8, 2:8] = day(date(2026, 3, 1))
    a = alert_polygons(read_dist_raster(*write_layers(tmp_path, status, days)), AlertPolicy())[0]
    b = a.model_copy(update={"tile": "21MYN", "stage": "provisional"})
    far = a.model_copy(update={"tile": "21MYN", "geometry": mapping(box(0, 0, 0.001, 0.001))})
    merged = merge_across_tiles([a, b, far], date_gap_days=30)
    assert len(merged) == 2
    assert merged[0].tile == "21MXN+21MYN" and merged[0].stage == "confirmed"


def cmr_entry(stem: str, *, with_date: bool = True) -> dict:
    base = "https://data.example.gov/opera"
    links = [
        {
            "rel": "http://esipfed.org/ns/fedsearch/1.1/data#",
            "href": f"{base}/{stem}_GEN-DIST-STATUS.tif",
        },
        {
            "rel": "http://esipfed.org/ns/fedsearch/1.1/data#",
            "href": f"s3://bucket/{stem}_GEN-DIST-DATE.tif",
        },
        {
            "rel": "http://esipfed.org/ns/fedsearch/1.1/browse#",
            "href": f"{base}/{stem}_GEN-DIST-DATE.tif",
        },
    ]
    if with_date:
        links.append(
            {
                "rel": "http://esipfed.org/ns/fedsearch/1.1/data#",
                "href": f"{base}/{stem}_GEN-DIST-DATE.tif",
            }
        )
    return {"links": links}


def test_only_https_data_links_are_taken_from_the_catalog():
    from understory_core.opera_dist import layer_urls

    urls = layer_urls(cmr_entry(STEM), "S1")
    assert set(urls) == {"GEN-DIST-STATUS", "GEN-DIST-DATE"}
    assert all(u.startswith("https://") for u in urls.values())
    assert set(layer_urls(cmr_entry(STEM, with_date=False), "S1")) == {"GEN-DIST-STATUS"}


def test_catalog_keeps_the_newest_complete_entry_per_tile():
    from understory_core.opera_dist import latest_per_tile

    old = STEM.replace("20260611T000000Z_20260611", "20260501T000000Z_20260501")
    other = STEM.replace("T21MXN", "T21MYN")
    incomplete = STEM.replace("20260611T000000Z_20260611", "20260701T000000Z_20260701")
    picked = latest_per_tile(
        [cmr_entry(old), cmr_entry(STEM), cmr_entry(other), cmr_entry(incomplete, with_date=False)],
        "S1",
    )
    assert [(n.tile, n.acquired.month) for n, _ in picked] == [("21MXN", 6), ("21MYN", 6)]


def test_a_few_confirmed_pixels_do_not_make_a_mostly_first_alert_confirmed():
    from understory_core.opera_dist import _dominant_status

    # 200 first-detection low-confidence pixels (1) and 3 confirmed high (6).
    codes = np.array([1] * 200 + [6] * 3)
    assert _dominant_status(codes) == ("first", "low")
    # Half or more at confirmed or beyond: confirmed; high needs half high too.
    assert _dominant_status(np.array([3] * 5 + [1] * 5)) == ("confirmed", "low")
    assert _dominant_status(np.array([2] * 3 + [6] * 3 + [1] * 2)) == ("provisional", "low")
    assert _dominant_status(np.array([5] * 3 + [6] * 3 + [1] * 2)) == ("provisional", "high")
    assert _dominant_status(np.array([8, 8, 7, 1])) == ("finished", "high")


def test_a_clip_that_only_touches_the_aoi_leaves_no_alert():
    from understory_core.opera_dist import _polygon_part

    aoi = box(0, 0, 1, 1)
    assert _polygon_part(box(1, 0, 2, 1).intersection(aoi)) is None
    assert _polygon_part(box(0.5, 0, 2, 1).intersection(aoi)) is not None
    mixed = box(0, 0, 1, 1).union(box(1, 1, 2, 2)).intersection(box(0, 0, 1.0, 1.0))
    part = _polygon_part(mixed)
    assert part is not None
    assert part.area == pytest.approx(1.0)


def test_a_clipped_alert_is_size_checked_and_voted_on_inside_the_aoi(tmp_path):
    status = np.zeros((20, 20), np.uint8)
    days = np.full((20, 20), -1, np.int16)
    # Columns 2-6 first-detection high (4), columns 7-11 confirmed high (6).
    status[2:12, 2:7] = 4
    status[2:12, 7:12] = 6
    days[2:12, 2:12] = day(date(2026, 3, 1))
    raster = read_dist_raster(*write_layers(tmp_path, status, days))
    policy = AlertPolicy(min_confidence="high", min_stage="first")
    whole = shape(alert_polygons(raster, policy)[0].geometry)
    minx, miny, maxx, maxy = whole.bounds
    west = box(minx, miny, minx + (maxx - minx) * 0.45, maxy)
    east = box(minx + (maxx - minx) * 0.55, miny, maxx, maxy)
    assert alert_polygons(raster, policy)[0].stage == "confirmed"  # half are confirmed
    assert alert_polygons(raster, policy, clip_to=west)[0].stage == "first"
    assert alert_polygons(raster, policy, clip_to=east)[0].stage == "confirmed"
    sliver = box(minx, miny, minx + (maxx - minx) * 0.02, maxy)  # about 0.18 ha inside
    assert alert_polygons(raster, policy, clip_to=sliver) == []

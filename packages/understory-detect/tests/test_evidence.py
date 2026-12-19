"""Per-polygon evidence: masks, the onset rule, and an end-to-end extraction."""

from __future__ import annotations

import csv
import json

import numpy as np
import pytest
import xarray as xr
import yaml
from shapely.geometry import box, mapping
from understory_core.aoi import AreaOfInterest
from understory_core.stack import CoherenceStack
from understory_detect.evidence import (
    EvidenceConfig,
    extract_evidence,
    inside_mask,
    main,
    onset,
    ring_mask,
    to_rows,
    to_stack_crs,
)
from understory_detect.synthetic import (
    PlantedDisturbance,
    SceneConfig,
    generate_scene,
    truth_features,
)

DAYS = [12] * 12
SCENE = SceneConfig(
    n_pixels=60,
    n_steps=12,
    looks=50,
    base_coherence=0.62,
    temporal_sigma=0.02,
    b_perp_m=[40.0] * 12,
    temporal_baseline_days=DAYS,
    disturbances=[
        PlantedDisturbance(
            id="clearing", shape="blob", center=(0.3, 0.3), size_px=8, coherence=0.2, from_step=6
        ),
        PlantedDisturbance(
            id="rain",
            shape="blob",
            center=(0.7, 0.7),
            size_px=8,
            coherence=0.3,
            from_step=8,
            persistent=False,
        ),
    ],
)
AOI = {
    "name": "evidence-test",
    "geometry": mapping(box(SCENE.lon_min, SCENE.lat_min, SCENE.lon_max, SCENE.lat_max)),
}


def scene_stack() -> CoherenceStack:
    return CoherenceStack(generate_scene(SCENE), AreaOfInterest.model_validate(AOI))


def control_feature() -> dict:
    lon = SCENE.lon_min + 0.75 * (SCENE.lon_max - SCENE.lon_min)
    lat = SCENE.lat_max - 0.25 * (SCENE.lat_max - SCENE.lat_min)
    return {
        "type": "Feature",
        "properties": {"id": "control"},
        "geometry": mapping(box(lon - 0.004, lat - 0.004, lon + 0.004, lat + 0.004)),
    }


def test_inside_mask_uses_pixel_centres_and_flags_sub_pixel_polygons():
    xs, ys = np.arange(10.0), np.arange(10.0)[::-1]
    mask, sub = inside_mask(box(2.5, 2.5, 5.5, 4.5), xs, ys)
    assert not sub and mask.sum() == 6
    mask, sub = inside_mask(box(3.1, 3.1, 3.4, 3.4), xs, ys)
    assert sub and mask.sum() == 1 and mask[np.flatnonzero(ys == 3)[0], 3]


def test_ring_leaves_a_gap_and_skips_other_polygons():
    inside = np.zeros((15, 15), bool)
    inside[6:9, 6:9] = True
    exclude = inside.copy()
    exclude[6:9, 11:13] = True
    ring = ring_mask(inside, exclude, ring_px=2, gap_px=1)
    assert not (ring & inside).any()
    assert not ring[5:10, 5:10].any(), "the one-pixel gap stays empty"
    assert ring[4, 7] and ring[3, 7] and not ring[2, 7]
    assert not ring[6:9, 11:13].any()


def test_onset_needs_consecutive_pairs():
    assert onset([None, 0.1, 0.6, 0.2, 0.7, 0.8], 0.5, 2) == 4
    assert onset([0.9, None, 0.9], 0.5, 2) is None
    assert onset([0.0, 0.6], 0.5, 1) == 1


def test_polygons_are_reprojected_onto_a_projected_stack():
    xs = 500_000.0 + 20.0 * np.arange(50)
    ys = 9_200_000.0 - 20.0 * np.arange(50)
    data = xr.Dataset(
        {"coherence": (("time", "y", "x"), np.zeros((1, 50, 50)))},
        coords={"time": [np.datetime64("2026-01-01")], "y": ys, "x": xs},
        attrs={"crs": "EPSG:32721"},
    )
    stack = CoherenceStack(data, AreaOfInterest.model_validate(AOI))
    from pyproj import Transformer

    to_wgs84 = Transformer.from_crs("EPSG:32721", "EPSG:4326", always_xy=True)
    lon0, lat0 = to_wgs84.transform(500_200.0, 9_199_200.0)
    lon1, lat1 = to_wgs84.transform(500_400.0, 9_199_000.0)
    projected = to_stack_crs(box(lon0, lat1, lon1, lat0), stack)
    mask, sub = inside_mask(projected, xs, ys)
    assert not sub and 90 <= mask.sum() <= 121


def test_extraction_finds_the_clearing_and_not_the_rain_or_the_control():
    features = [*truth_features(SCENE), control_feature()]
    report = extract_evidence(scene_stack(), features, EvidenceConfig())
    by_id = {p.id: p for p in report.polygons}
    clearing, rain, control = by_id["clearing"], by_id["rain"], by_id["control"]
    assert clearing.onset_pair in (6, 7)
    assert clearing.series[9].contrast is not None and clearing.series[9].contrast > 0.25
    assert (
        rain.onset_pair is None
        and rain.series[8].contrast is not None
        and rain.series[8].contrast > 0.15
    )
    assert control.onset_pair is None
    assert all(p.series[0].z_median is None for p in report.polygons), "no history, no residual"
    assert report.priors_version == "v0-literature-priors"
    assert clearing.series[3].granule_id == "synthetic-003"
    assert len(to_rows(report)) == 3 * SCENE.n_steps


def test_cli_writes_json_and_csv_with_the_polygon_file_hash(tmp_path):
    store = tmp_path / "scene.zarr"
    generate_scene(SCENE).to_zarr(store, mode="w")
    (tmp_path / "aoi.yaml").write_text(yaml.safe_dump(AOI))
    polygons = tmp_path / "labels.geojson"
    polygons.write_text(
        json.dumps({"type": "FeatureCollection", "features": truth_features(SCENE)})
    )
    out, table = tmp_path / "evidence.json", tmp_path / "evidence.csv"
    assert (
        main(
            [
                str(store),
                "--aoi",
                str(tmp_path / "aoi.yaml"),
                "--polygons",
                str(polygons),
                "--out",
                str(out),
                "--csv",
                str(table),
            ]
        )
        == 0
    )
    report = json.loads(out.read_text())
    assert (
        report["polygons_source"]["polygons"] == 2
        and len(report["polygons_source"]["sha256"]) == 64
    )
    with table.open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2 * SCENE.n_steps and rows[0]["polygon_id"] == "clearing"
    # An unobserved plot must be told apart from a plot with no change.
    assert rows[0]["outside_stack"] == "False" and int(rows[0]["n_pixels"]) > 0


@pytest.mark.parametrize("ring_px", [1, 4])
def test_ring_width_is_configurable(ring_px):
    report = extract_evidence(
        scene_stack(), truth_features(SCENE)[:1], EvidenceConfig(ring_px=ring_px)
    )
    assert report.polygons[0].ring_pixels > 0


def test_methodology_version_matches_the_document():
    import re
    from pathlib import Path

    from understory_detect.cli import METHODOLOGY_VERSION

    text = (Path(__file__).parents[3] / "docs" / "METHODOLOGY.md").read_text()
    header = re.search(r"\*\*Version (\S+) \(draft\)\*\*", text)
    latest = re.search(r"^## Changelog\n\n- \*\*(\S+)\*\*", text, re.M)
    assert header and latest
    assert header.group(1) == latest.group(1) == METHODOLOGY_VERSION


def test_a_plot_off_the_stack_gets_no_series_from_the_edge_pixel():
    xs, ys = np.arange(10.0), np.arange(10.0)[::-1]
    mask, sub = inside_mask(box(40.0, 40.0, 40.3, 40.3), xs, ys)
    assert not mask.any() and not sub
    # Just past the outer centre but within half a pixel is still on the grid.
    mask, sub = inside_mask(box(9.2, 4.1, 9.4, 4.3), xs, ys)
    assert sub and mask.sum() == 1

    lon, lat = SCENE.lon_max + 1.0, SCENE.lat_max + 1.0
    far = {
        "type": "Feature",
        "properties": {"id": 0},
        "geometry": mapping(box(lon, lat, lon + 0.004, lat + 0.004)),
    }
    report = extract_evidence(scene_stack(), [far, control_feature()], EvidenceConfig())
    off, control = report.polygons
    assert off.id == "0", "an id of 0 is kept, not replaced by a position"
    assert off.outside_stack and off.n_pixels == 0 and off.onset_pair is None
    assert all(p.inside_median is None for p in off.series)
    assert not control.outside_stack and control.n_pixels > 0


def test_evidence_counts_the_direction_the_detector_looks_for():
    from understory_detect.detectors import V1Config

    features = truth_features(SCENE)
    loss = extract_evidence(scene_stack(), features, EvidenceConfig())
    gain = extract_evidence(
        scene_stack(), features, EvidenceConfig(detector=V1Config(direction="gain"))
    )
    clearing_loss = next(p for p in loss.polygons if p.id == "clearing")
    clearing_gain = next(p for p in gain.polygons if p.id == "clearing")
    assert clearing_loss.onset_pair is not None
    # The clearing loses coherence: a gain detector sees no gain there.
    assert clearing_gain.onset_pair is None
    assert "gain direction" in gain.rule


def test_a_bare_polygon_file_is_one_plot(tmp_path):
    from understory_detect.evidence import read_features

    path = tmp_path / "plot.geojson"
    path.write_text(json.dumps(mapping(box(0, 0, 1, 1))))
    polygons, source = read_features(path)
    assert len(polygons) == 1 and source["polygons"] == 1

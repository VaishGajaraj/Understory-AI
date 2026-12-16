"""reference-replay: an alert product scored through the harness."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from shapely.geometry import box, mapping
from understory_core.aoi import AreaOfInterest
from understory_core.stack import CoherenceStack
from understory_detect.cli import resolve_config_paths
from understory_detect.detectors import build_detector
from understory_detect.reference import ReferenceReplayDetector, find_granules
from understory_detect.synthetic import SceneConfig, generate_scene
from understory_detect.synthetic_dist import FixtureAlert, write_dist_granule

SCENE = SceneConfig(n_pixels=40, n_steps=8)
AOI = AreaOfInterest.model_validate(
    {
        "name": "replay-test",
        "geometry": mapping(box(SCENE.lon_min, SCENE.lat_min, SCENE.lon_max, SCENE.lat_max)),
    }
)
BOUNDS = (SCENE.lon_min - 0.01, SCENE.lat_min - 0.01, SCENE.lon_max + 0.01, SCENE.lat_max + 0.01)
INSIDE = mapping(box(-55.01, -7.01, -55.0, -7.0))
OUTSIDE = mapping(box(-54.9, -7.01, -54.89, -7.0))


def write(tmp_path, tile="21MXN", acquired=datetime(2026, 4, 1), alerts=None):
    return write_dist_granule(
        tmp_path,
        product="S1",
        tile=tile,
        acquired=acquired,
        crs="EPSG:32721",
        bounds_wgs84=(BOUNDS[0] - 0.12, *BOUNDS[1:]),
        alerts=alerts if alerts is not None else [FixtureAlert(INSIDE, date(2026, 1, 20), 6)],
    )


def detector(tmp_path, **config):
    return build_detector("reference-replay", {"granule_dir": str(tmp_path), **config})


def stack():
    return CoherenceStack(generate_scene(SCENE), AOI)


def test_only_the_newest_granule_per_tile_is_read(tmp_path):
    write(tmp_path, acquired=datetime(2026, 2, 1))
    newest = write(tmp_path, acquired=datetime(2026, 4, 1))
    write(tmp_path, tile="21MYN")
    found = find_granules(tmp_path, "S1")
    assert len(found) == 2
    assert newest in found


def test_alerts_become_detections_dated_by_the_product(tmp_path):
    write(tmp_path)
    detections = detector(tmp_path).detect(stack())
    assert len(detections) == 1
    det = detections[0]
    assert det.first_seen.date() == date(2026, 1, 20)
    assert det.score == 0.9 and det.persistence_passes == 3
    assert det.area_ha == pytest.approx(123, rel=0.05)  # 0.01 deg square near 7 S


def test_alerts_outside_the_aoi_or_the_stack_period_are_dropped(tmp_path):
    late = SCENE.pair_dates()[-1] + timedelta(days=40)
    write(
        tmp_path,
        alerts=[FixtureAlert(OUTSIDE, date(2026, 1, 20), 6), FixtureAlert(INSIDE, late, 6)],
    )
    assert detector(tmp_path).detect(stack()) == []


def test_low_confidence_alerts_follow_the_policy(tmp_path):
    write(tmp_path, alerts=[FixtureAlert(INSIDE, date(2026, 1, 20), 3)])
    assert detector(tmp_path).detect(stack()) == []
    loose = detector(tmp_path, policy={"min_confidence": "low"})
    assert [d.score for d in loose.detect(stack())] == [0.75]


def test_an_empty_archive_is_an_error_not_zero_detections(tmp_path):
    with pytest.raises(FileNotFoundError, match="fetch_opera_dist"):
        detector(tmp_path).detect(stack())


def test_registry_and_relative_paths(tmp_path):
    assert isinstance(detector(tmp_path), ReferenceReplayDetector)
    resolved = resolve_config_paths({"granule_dir": "data/dist", "other": "x"}, tmp_path)
    assert resolved == {"granule_dir": str(tmp_path / "data/dist"), "other": "x"}
    assert resolve_config_paths({"granule_dir": "/abs"}, tmp_path)["granule_dir"] == "/abs"

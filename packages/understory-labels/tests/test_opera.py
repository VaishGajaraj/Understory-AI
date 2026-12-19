"""OPERA DIST-ALERT-HLS alerts -> label records."""

import json

import pytest
from understory_labels.events import DisturbanceEvent
from understory_labels.opera import convert_alert, convert_alerts
from understory_labels.validate import validate_file


def alert(**overrides):
    base = {
        "product": "HLS",
        "tile": "47QPC",
        "granule_acquired": "2026-08-30T03:40:00",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[99, 20], [99.01, 20], [99.01, 20.01], [99, 20.01], [99, 20]]],
        },
        "first_date": "2026-07-14",
        "last_date": "2026-07-20",
        "area_ha": 3.2,
        "n_pixels": 36,
        "stage": "confirmed",
        "confidence": "high",
    }
    return {**base, **overrides}


def test_converted_collection_passes_the_library_validator(tmp_path):
    path = tmp_path / "alerts.geojson"
    path.write_text(
        json.dumps(convert_alerts([alert(), alert(stage="first")], aoi_name="a", biome="b"))
    )
    assert validate_file(path) == []


def test_confirmed_alert_is_a_confirmed_record_with_its_optical_date():
    feature = convert_alert(alert(), aoi_name="sierra-madre-t99", biome="pine-oak", index=0)
    event = DisturbanceEvent.from_feature(feature)
    assert event.status == "confirmed"
    assert str(event.optical_alert_date) == "2026-07-14"
    assert str(event.date_window.start) == "2026-06-14"
    assert "DIST-ALERT-HLS" in event.evidence_source


@pytest.mark.parametrize("stage", ["first", "provisional"])
def test_unconfirmed_alerts_import_as_candidates(stage):
    feature = convert_alert(alert(stage=stage), aoi_name="a", biome="b", index=1)
    assert DisturbanceEvent.from_feature(feature).status == "candidate"


def test_radar_alerts_never_become_labels():
    with pytest.raises(ValueError, match="reference-replay"):
        convert_alert(alert(product="S1"), aoi_name="a", biome="b", index=0)


def test_collection_is_date_ordered_with_stable_ids():
    later = alert(first_date="2026-09-01", last_date="2026-09-01")
    collection = convert_alerts([later, alert()], aoi_name="aoi", biome="b")
    ids = [f["properties"]["id"] for f in collection["features"]]
    dates = [f["properties"]["optical_alert_date"] for f in collection["features"]]
    assert ids[0] == "aoi-opera-hls-47qpc-20260714-" + ids[0].rsplit("-", 1)[1]
    assert ids[1].startswith("aoi-opera-hls-47qpc-20260901-")
    assert dates == sorted(dates)


def test_ids_name_the_alert_so_a_new_earlier_alert_renumbers_nothing():
    later = alert(first_date="2026-09-01", last_date="2026-09-01")
    before = convert_alerts([later], aoi_name="aoi", biome="b")
    earlier = alert(
        first_date="2026-06-01",
        last_date="2026-06-02",
        geometry={
            "type": "Polygon",
            "coordinates": [[[98, 20], [98.01, 20], [98.01, 20.01], [98, 20.01], [98, 20]]],
        },
    )
    after = convert_alerts([later, earlier], aoi_name="aoi", biome="b")
    old_id = before["features"][0]["properties"]["id"]
    assert old_id in [f["properties"]["id"] for f in after["features"]]


def test_identical_outlines_get_numbered_ids(tmp_path):
    collection = convert_alerts([alert(), alert()], aoi_name="aoi", biome="b")
    ids = [f["properties"]["id"] for f in collection["features"]]
    assert ids[1] == f"{ids[0]}-2"
    path = tmp_path / "x.geojson"
    path.write_text(json.dumps(collection))
    assert validate_file(path) == []


def test_a_sliver_with_no_area_keeps_no_area_and_still_validates(tmp_path):
    feature = convert_alert(alert(area_ha=0.0), aoi_name="a", biome="b", index=0)
    assert "area_ha" not in feature["properties"]
    path = tmp_path / "x.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
    assert validate_file(path) == []

from pathlib import Path

import pytest
from understory_labels.events import load_collection
from understory_labels.validate import validate_file

DATA_DIR = Path(__file__).parents[1] / "data" / "events"


def test_all_committed_label_files_are_valid():
    files = sorted(DATA_DIR.glob("*.geojson"))
    assert files, "no label files found — the toy fixtures should exist"
    for path in files:
        assert validate_file(path) == []


def test_load_toy_fixtures():
    events = load_collection(DATA_DIR / "toy-fixtures.geojson")
    assert {e.id for e in events} == {"toy-road-001", "toy-rain-001"}
    statuses = {e.id: e.status for e in events}
    assert statuses["toy-road-001"] == "confirmed"
    assert statuses["toy-rain-001"] == "rejected"


def test_invalid_date_window_rejected():
    from datetime import date

    from understory_labels.events import DateWindow

    with pytest.raises(ValueError):
        DateWindow(start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_an_unknown_field_is_an_error_not_silently_dropped():
    import pytest
    from understory_labels.events import DisturbanceEvent

    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0, 0]},
        "properties": {
            "id": "x-1",
            "schema_version": "0.1.0",
            "date_window": {"start": "2026-01-01", "end": "2026-01-10"},
            "event_class": "clearing",
            "status": "confirmed",
            "biome": "b",
            "evidence_source": "e",
            "optical_alert_dat": "2026-01-05",
        },
    }
    with pytest.raises(ValueError, match="optical_alert_dat"):
        DisturbanceEvent.from_feature(feature)


def test_validator_reports_bad_files_and_ids_repeated_across_files(tmp_path, capsys):
    import json

    from understory_labels.validate import main

    good = json.loads((DATA_DIR / "toy-fixtures.geojson").read_text())
    (tmp_path / "a.geojson").write_text(json.dumps(good))
    (tmp_path / "b.geojson").write_text(json.dumps(good))
    (tmp_path / "c.geojson").write_text("{not json")
    (tmp_path / "d.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [1]}))
    code = main([str(tmp_path / n) for n in ("a.geojson", "b.geojson", "c.geojson", "d.geojson")])
    assert code == 1
    err = capsys.readouterr().err
    assert "b.geojson: feature[0]: duplicate id" in err and "(also in" in err
    assert "c.geojson: cannot read" in err
    assert "d.geojson: feature[0]: not an object" in err

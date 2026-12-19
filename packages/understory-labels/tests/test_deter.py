"""DETER importer behaviour.

Fixtures use the real DETER class vocabulary and field spellings, including the
accented and shapefile-truncated variants, because the field names drifting
between releases is the failure mode most likely to silently drop labels.
"""

import json
from datetime import date

import pytest
from shapely.geometry import box
from understory_labels.deter import (
    DETER_CLASS_MAP,
    convert_collection,
    convert_feature,
    main,
)
from understory_labels.validate import validate_file


def deter_feature(
    *,
    classname: str = "DEGRADACAO",
    view_date: str = "2026-07-10",
    area_km: float = 0.12,
    bounds: tuple[float, float, float, float] = (-55.5, -7.1, -55.49, -7.09),
    id_field: str | None = "1234",
    class_key: str = "CLASSNAME",
    date_key: str = "VIEW_DATE",
) -> dict:
    properties: dict = {class_key: classname, date_key: view_date, "AREAMUNKM": area_km}
    if id_field is not None:
        properties["ID"] = id_field
    return {
        "type": "Feature",
        "geometry": json.loads(json.dumps(box(*bounds).__geo_interface__)),
        "properties": properties,
    }


def test_class_map_covers_the_degradation_classes_the_benchmark_cares_about():
    """Degradation and selective cutting are the under-canopy cases; they must
    not collapse into 'clearing', which optical already catches easily."""
    assert DETER_CLASS_MAP["degradacao"] == "selective-logging"
    assert DETER_CLASS_MAP["cs_desordenado"] == "selective-logging"
    assert DETER_CLASS_MAP["cs_geometrico"] == "selective-logging"
    assert DETER_CLASS_MAP["desmatamento_cr"] == "clearing"
    assert DETER_CLASS_MAP["mineracao"] == "mining"


@pytest.mark.parametrize(
    "raw",
    ["DEGRADACAO", "DEGRADAÇÃO", "Degradacao", "degradacao", "CS DESORDENADO", "cs-desordenado"],
)
def test_class_names_normalize_across_release_spellings(raw):
    record = convert_feature(
        deter_feature(classname=raw),
        aoi_name="amazon-para",
        biome="amazon-moist-forest",
        release="DETER-Amz 2026-07",
        index=0,
    )
    assert record["properties"]["event_class"] in ("selective-logging",)


def test_view_date_becomes_a_window_not_a_point_date():
    """view_date is a cloud-free-observation date, so the event is only known to
    lie in a window ending there. Encoding it as a point date would score a
    detector as early or late for reasons that are about cloud, not logging."""
    record = convert_feature(
        deter_feature(view_date="2026-07-10"),
        aoi_name="amazon-para",
        biome="amazon-moist-forest",
        release="DETER-Amz 2026-07",
        index=0,
        lookback_days=15,
    )
    window = record["properties"]["date_window"]
    assert window["start"] == "2026-06-25"
    assert window["end"] == "2026-07-10"


def test_optical_alert_date_is_populated_for_the_lead_metric():
    """DETER *is* optical, so its detection date is exactly the baseline the
    lead-over-optical metric measures against. Free, and the whole reason this
    importer is worth having."""
    record = convert_feature(
        deter_feature(view_date="2026-07-10"),
        aoi_name="amazon-para",
        biome="amazon-moist-forest",
        release="DETER-Amz 2026-07",
        index=0,
    )
    assert record["properties"]["optical_alert_date"] == "2026-07-10"


def test_area_converts_km2_to_hectares():
    record = convert_feature(
        deter_feature(area_km=0.12),
        aoi_name="amazon-para",
        biome="amazon-moist-forest",
        release="r",
        index=0,
    )
    assert record["properties"]["area_ha"] == pytest.approx(12.0)


def test_missing_class_or_date_raises_rather_than_guessing():
    bad_class = deter_feature()
    del bad_class["properties"]["CLASSNAME"]
    with pytest.raises(ValueError, match="class"):
        convert_feature(bad_class, aoi_name="a", biome="b", release="r", index=0)

    bad_date = deter_feature()
    del bad_date["properties"]["VIEW_DATE"]
    with pytest.raises(ValueError, match="view_date"):
        convert_feature(bad_date, aoi_name="a", biome="b", release="r", index=0)


def test_unmapped_class_becomes_other_rather_than_being_dropped():
    """A silently dropped polygon is a missing true positive, which inflates
    precision by shrinking the scoring set."""
    record = convert_feature(
        deter_feature(classname="NOVA_CLASSE_2027"),
        aoi_name="a",
        biome="b",
        release="r",
        index=0,
    )
    assert record["properties"]["event_class"] == "other"


def test_features_outside_the_aoi_are_dropped_and_straddlers_clipped():
    inside = deter_feature(bounds=(-55.5, -7.1, -55.49, -7.09), id_field="in")
    outside = deter_feature(bounds=(-50.0, -3.0, -49.99, -2.99), id_field="out")
    straddling = deter_feature(bounds=(-55.95, -7.1, -55.85, -7.05), id_field="edge")
    clip = box(-55.9, -7.6, -54.8, -6.6)

    features, tally = convert_collection(
        [inside, outside, straddling],
        aoi_name="amazon-para",
        biome="amazon-moist-forest",
        release="DETER-Amz 2026-07",
        clip=clip,
        min_area_ha=0.0,
    )
    assert tally["dropped_outside_aoi"] == 1
    assert tally["kept"] == 2

    from shapely.geometry import shape

    edge = next(f for f in features if f["properties"]["id"].endswith("edge"))
    assert shape(edge["geometry"]).within(clip.buffer(1e-9)), (
        "a polygon straddling the AOI edge must be clipped, not kept whole — "
        "otherwise the detector is credited for area outside the stack"
    )


def test_window_filter_keeps_events_overlapping_the_stack_window():
    """Overlap, not containment: an event whose window straddles the stack
    boundary is still detectable inside it."""
    straddles_start = deter_feature(view_date="2026-06-20", id_field="a")
    well_before = deter_feature(view_date="2026-01-05", id_field="b")
    well_after = deter_feature(view_date="2026-12-20", id_field="c")

    _, tally = convert_collection(
        [straddles_start, well_before, well_after],
        aoi_name="amazon-para",
        biome="amazon-moist-forest",
        release="r",
        start=date(2026, 6, 17),
        end=date(2026, 7, 27),
        min_area_ha=0.0,
    )
    assert tally["kept"] == 1
    assert tally["dropped_outside_window"] == 2


def test_tiny_polygons_below_the_detectable_size_are_dropped():
    tiny = deter_feature(area_km=0.0001, id_field="tiny")  # 0.01 ha
    ok = deter_feature(area_km=0.5, id_field="ok")
    _, tally = convert_collection([tiny, ok], aoi_name="a", biome="b", release="r", min_area_ha=0.5)
    assert tally["dropped_too_small"] == 1
    assert tally["kept"] == 1


def test_ids_are_unique_even_when_the_source_repeats_them():
    repeated = [deter_feature(id_field="777"), deter_feature(id_field="777")]
    features, _ = convert_collection(
        repeated, aoi_name="amazon-para", biome="b", release="r", min_area_ha=0.0
    )
    ids = [f["properties"]["id"] for f in features]
    assert len(set(ids)) == len(ids)


def test_output_validates_against_the_published_schema(tmp_path):
    """The importer is only useful if its output passes the same gate a
    hand-written contribution does."""
    out = tmp_path / "derived" / "amazon-para-deter.geojson"
    source = tmp_path / "deter.geojson"
    source.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    deter_feature(classname="DEGRADACAO", id_field="1"),
                    deter_feature(classname="MINERACAO", id_field="2"),
                    deter_feature(classname="DESMATAMENTO_CR", id_field="3"),
                ],
            }
        )
    )
    aoi = tmp_path / "aoi.yaml"
    aoi.write_text(
        "name: amazon-para\n"
        "biome: amazon-moist-forest\n"
        "geometry:\n"
        "  type: Polygon\n"
        "  coordinates:\n"
        "    - - [-55.9, -7.6]\n"
        "      - [-54.8, -7.6]\n"
        "      - [-54.8, -6.6]\n"
        "      - [-55.9, -6.6]\n"
        "      - [-55.9, -7.6]\n"
    )

    code = main(
        [
            str(source),
            "--out",
            str(out),
            "--aoi",
            str(aoi),
            "--release",
            "DETER-Amz 2026-07",
            "--min-area-ha",
            "0",
        ]
    )
    assert code == 0
    assert validate_file(out) == []

    collection = json.loads(out.read_text())
    assert len(collection["features"]) == 3
    assert "CC-BY-SA" in collection["description"], (
        "the derived collection must carry its own licence, not the library's"
    )


def test_refuses_to_vendor_cc_by_sa_data_into_the_cc_by_collection(tmp_path, capsys):
    """DETER is CC-BY-SA 4.0; data/events/ is CC-BY 4.0. Writing there would
    relicense the collection by accident."""
    source = tmp_path / "deter.geojson"
    source.write_text(json.dumps({"type": "FeatureCollection", "features": [deter_feature()]}))
    forbidden = tmp_path / "packages" / "understory-labels" / "data" / "events" / "x.geojson"

    code = main(
        [str(source), "--out", str(forbidden), "--aoi-name", "amazon-para", "--release", "r"]
    )
    assert code == 2
    assert not forbidden.exists()
    assert "CC-BY-SA" in capsys.readouterr().err


def test_a_polygon_that_only_touches_the_aoi_edge_is_dropped():
    aoi = box(-55.5, -7.1, -55.49, -7.09)
    touching = deter_feature(bounds=(-55.49, -7.1, -55.48, -7.09))
    kept, tally = convert_collection([touching], aoi_name="a", biome="b", release="r", clip=aoi)
    assert kept == []
    assert tally["dropped_outside_aoi"] == 1


def test_a_clipped_polygon_reports_the_area_inside_the_aoi():
    # A 0.02 x 0.01 degree box near 7 S is about 245 ha; half of it is inside.
    feature = deter_feature(bounds=(-55.5, -7.1, -55.48, -7.09), area_km=2.45)
    aoi = box(-55.5, -7.1, -55.49, -7.09)
    kept, _ = convert_collection(
        [feature], aoi_name="a", biome="b", release="r", clip=aoi, min_area_ha=0
    )
    area = kept[0]["properties"]["area_ha"]
    assert 118 < area < 126  # about half of 245 ha, not DETER's whole 245
    sliver = deter_feature(bounds=(-55.49001, -7.1, -55.48, -7.09), area_km=1.2)
    kept, tally = convert_collection([sliver], aoi_name="a", biome="b", release="r", clip=aoi)
    assert kept == [] and tally["dropped_too_small"] == 1


def test_a_missing_area_is_measured_from_the_polygon():
    feature = deter_feature()
    del feature["properties"]["AREAMUNKM"]
    area = convert_feature(feature, aoi_name="a", biome="b", release="r", index=0)["properties"]
    assert 115 < area["area_ha"] < 130  # 0.01 degree square near 7 S, about 122 ha


def test_the_conservation_unit_area_is_not_taken_as_the_polygon_area():
    feature = deter_feature()
    del feature["properties"]["AREAMUNKM"]
    feature["properties"]["AREAUCKM"] = 0.001
    area = convert_feature(feature, aoi_name="a", biome="b", release="r", index=0)["properties"]
    assert area["area_ha"] > 10


def test_decomposed_accents_fold_like_precomposed_ones():
    import unicodedata

    raw = unicodedata.normalize("NFD", "DEGRADAÇÃO")
    feature = convert_feature(
        deter_feature(classname=raw), aoi_name="a", biome="b", release="r", index=0
    )
    assert feature["properties"]["event_class"] == "selective-logging"


def test_a_datetime_view_date_becomes_a_date():
    from datetime import datetime

    from understory_labels.deter import _parse_view_date

    assert _parse_view_date(datetime(2026, 3, 1, 10)) == date(2026, 3, 1)


def test_a_feature_with_no_shape_and_no_area_converts_without_an_area():
    feature = deter_feature()
    del feature["properties"]["AREAMUNKM"]
    feature["geometry"] = None
    record = convert_feature(feature, aoi_name="a", biome="b", release="r", index=0)
    assert "area_ha" not in record["properties"]

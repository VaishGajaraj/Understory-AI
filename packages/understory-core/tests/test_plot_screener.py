import json

import numpy as np
import pytest
from shapely.geometry import Point, box
from understory_core.plot_screener import (
    CHANGE,
    CHECK,
    LOSS_NO_RADAR,
    NO_CHANGE,
    NO_FOREST,
    OUTSIDE,
    RADAR_ONLY,
    STATUSES,
    UNWATCHED_LOSS_STEP,
    Plot,
    cap_to_area,
    classify,
    covering_window,
    footprint,
    group_of,
    loss_hectares,
    natural_key,
    plot_area_ha,
    plot_cells,
    read_plots,
    render_html,
    render_sheets,
    screen_cells,
    sheet,
    site_for,
    step_for,
    to_geojson,
    write_csv,
)
from understory_core.public_coherence import SITES

PARA = SITES["amazon-para"]  # tile -8..-7 N, -56..-55 E
NO_LOSS = {"2001-2019": 0.0, "2020": 0.0, "2021": 0.0, "2022-2025": 0.0}


def _write(tmp_path, features):
    path = tmp_path / "plots.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    return path


def test_read_plots_takes_ids_and_rejects_lines(tmp_path):
    feats = [
        {"type": "Feature", "properties": {"plot_id": "A"}, "geometry": mapping_point(-55.5, -7.5)},
        {"type": "Feature", "properties": {}, "geometry": mapping_point(-55.4, -7.4)},
    ]
    plots = read_plots(_write(tmp_path, feats))
    assert [p.plot_id for p in plots] == ["A", "feature-2"]
    line = {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}
    with pytest.raises(ValueError, match="geometry"):
        read_plots(_write(tmp_path, [{"type": "Feature", "properties": {}, "geometry": line}]))
    dup = [feats[0], feats[0]]
    with pytest.raises(ValueError, match="unique"):
        read_plots(_write(tmp_path, dup))


def mapping_point(lon, lat):
    return {"type": "Point", "coordinates": [lon, lat]}


def test_area_is_geodesic():
    # 0.01 degree square at the equator: ~1,106 m (latitude) x 1,113 m (longitude) = ~123.1 ha
    assert plot_area_ha(box(0, 0, 0.01, 0.01)) == pytest.approx(123.1, abs=0.2)
    assert plot_area_ha(Point(0, 0)) is None


def test_site_for_needs_the_whole_plot_inside():
    assert site_for(Point(-55.5, -7.5), {"p": PARA}) is PARA
    assert site_for(box(-55.01, -7.5, -54.99, -7.4), {"p": PARA}) is None


def test_point_footprint_is_its_radar_cell():
    cell = footprint(Point(-55.5001, -7.5001), PARA)
    step = 1 / 1200
    assert cell.bounds[2] - cell.bounds[0] == pytest.approx(step)
    assert cell.contains(Point(-55.5001, -7.5001))
    mask = plot_cells(cell, PARA, (1200, 1200))
    assert mask.sum() == 1


def test_loss_hectares_by_band():
    years = np.array([[0, 5, 20], [21, 22, 23]])
    inside = np.array([[True, True, True], [True, True, False]])
    out = loss_hectares(years, inside, 0.1)
    assert out == {"2001-2019": 0.1, "2020": 0.1, "2021": 0.1, "2022-2025": 0.1}


def test_classify_follows_the_pilot_statuses():
    loss21 = {**NO_LOSS, "2021": 0.5}
    assert classify(-1, False, NO_LOSS) == NO_CHANGE
    assert classify(-1, False, loss21) == LOSS_NO_RADAR
    assert classify(-1, False, {**NO_LOSS, "2020": 0.3}) == LOSS_NO_RADAR
    assert classify(-1, False, {**NO_LOSS, "2001-2019": 2.0}) == NO_CHANGE
    assert classify(0, True, {**NO_LOSS, "2022-2025": 1.2}) == CHECK
    assert classify(2, True, loss21) == CHECK
    assert classify(0, False, NO_LOSS) == RADAR_ONLY
    assert classify(1, True, NO_LOSS) == CHANGE


def test_screen_cells_takes_the_earliest_season_on_watched_forest():
    cells = np.array([True, True, True, False])
    forest = np.array([True, True, False, True])
    first = np.array([2, 1, 0, 0])  # cell 2 is not forest, cell 3 not in plot
    wait = np.array([-1, 2, 1, 1])
    facts = screen_cells(cells, forest, first, wait)
    assert facts["season"] == 1
    assert facts["flagged cells"] == 2
    assert facts["watched forest cells"] == 2
    assert facts["clear look"] is True


def test_sheet_statuses_for_outside_and_no_forest():
    plot = Plot("x", Point(0, 0))
    assert sheet(plot, None, None, None)["status"] == OUTSIDE
    facts = {
        "radar cells": 1,
        "watched forest cells": 0,
        "flagged cells": 0,
        "season": -1,
        "clear look": False,
    }
    row = sheet(plot, PARA, facts, NO_LOSS)
    assert row["status"] == NO_FOREST
    assert row["Hansen loss after 2020"] is False


def test_outputs_carry_every_plot_and_the_sources(tmp_path):
    facts = {
        "radar cells": 3,
        "watched forest cells": 3,
        "flagged cells": 1,
        "season": 2,
        "clear look": False,
    }
    rows = [
        sheet(Plot("a", box(-55.5, -7.5, -55.49, -7.49)), PARA, facts, NO_LOSS),
        sheet(Plot("b", Point(10, 10)), None, None, None),
    ]
    md = render_sheets(
        rows, {"forest_loss": {"name": "Hansen", "url": "https://example.org/hansen"}}
    )
    assert "## Plot a" in md and "## Plot b" in md
    assert RADAR_ONLY in md and OUTSIDE in md
    assert "https://example.org/hansen" in md
    write_csv(rows, tmp_path / "plots.csv")
    lines = (tmp_path / "plots.csv").read_text().splitlines()
    assert len(lines) == 3
    assert "Hansen loss 2021 ha" in lines[0]


def test_null_id_falls_back_to_plot_id(tmp_path):
    feats = [
        {
            "type": "Feature",
            "properties": {"id": None, "plot_id": "A"},
            "geometry": mapping_point(0, 0),
        },
        {
            "type": "Feature",
            "properties": {"id": None, "plot_id": "B"},
            "geometry": mapping_point(0, 1),
        },
    ]
    assert [p.plot_id for p in read_plots(_write(tmp_path, feats))] == ["A", "B"]


def test_area_ignores_ring_direction():
    from shapely.geometry import MultiPolygon, Polygon

    ccw = Polygon([(0, 0), (0.01, 0), (0.01, 0.01), (0, 0.01)])
    cw = Polygon([(1, 0), (1, 0.01), (1.01, 0.01), (1.01, 0)])
    one = plot_area_ha(ccw)
    assert one is not None
    assert plot_area_ha(MultiPolygon([ccw, cw])) == pytest.approx(2 * one, abs=0.05)
    with_hole = Polygon(
        [(0, 0), (0.01, 0), (0.01, 0.01), (0, 0.01)],
        [[(0.002, 0.002), (0.004, 0.002), (0.004, 0.004), (0.002, 0.004)]],  # hole drawn CCW
    )
    holed = plot_area_ha(with_hole)
    assert holed is not None and holed < one


def test_covering_window_includes_the_last_row_and_column():
    from affine import Affine

    transform = Affine(0.00025, 0, -60.0, 0, -0.00025, 0.0)  # Hansen 00N_060W grid
    step = 1 / 1200
    west, north = -55.5 - 0.5 * step, -7.5 + 0.5 * step  # a radar cell around (-55.5, -7.5)
    w = covering_window((west, north - step, west + step, north), transform)
    left = (west + 60.0) / 0.00025
    right = (west + step + 60.0) / 0.00025
    assert w.col_off <= left and w.col_off + w.width >= right
    assert w.width == int(np.ceil(right) - np.floor(left))


def test_loss_is_capped_at_the_plot_area():
    loss = {"2001-2019": 0.0, "2020": 0.0, "2021": 0.16, "2022-2025": 0.0}
    assert cap_to_area(loss, 0.02)["2021"] == 0.02
    assert cap_to_area(loss, None) == loss
    assert cap_to_area(loss, 1.0) == loss


def test_geojson_carries_each_plot_outline_and_flat_sheet():
    plots = [Plot("a", box(-55.5, -7.5, -55.49, -7.49)), Plot("b", Point(10, 10))]
    facts = {
        "radar cells": 3,
        "watched forest cells": 3,
        "flagged cells": 0,
        "season": -1,
        "clear look": False,
    }
    rows = [sheet(plots[0], PARA, facts, NO_LOSS), sheet(plots[1], None, None, None)]
    out = to_geojson(plots, rows, {})
    assert [f["id"] for f in out["features"]] == ["a", "b"]
    a, b = (f["properties"] for f in out["features"])
    assert a["status"] == NO_CHANGE and a["Hansen loss 2021 ha"] == 0.0
    assert "Hansen loss ha" not in a
    assert b["status"] == OUTSIDE and b["Hansen loss 2020 ha"] is None
    assert out["features"][1]["geometry"]["type"] == "Point"
    assert OUTSIDE in out["properties"]["statuses"]
    json.dumps(out)


def test_no_forest_plot_with_later_loss_is_a_check():
    facts = {
        "radar cells": 2,
        "watched forest cells": 0,
        "flagged cells": 0,
        "season": -1,
        "clear look": False,
    }
    row = sheet(Plot("x", Point(0, 0)), PARA, facts, {**NO_LOSS, "2021": 3.0})
    assert row["status"] == LOSS_NO_RADAR


def test_every_status_has_a_group():
    for status in STATUSES:
        group_of(status)


def test_html_report_orders_by_urgency_escapes_and_loads_nothing():
    facts_flagged = {
        "radar cells": 3,
        "watched forest cells": 3,
        "flagged cells": 1,
        "season": 1,
        "clear look": True,
    }
    rows = [
        sheet(
            Plot("calm", box(-55.5, -7.5, -55.49, -7.49)),
            PARA,
            {**facts_flagged, "season": -1, "flagged cells": 0},
            NO_LOSS,
        ),
        sheet(
            Plot("<b>late</b>", Point(-55.4, -7.4)), PARA, facts_flagged, {**NO_LOSS, "2021": 0.4}
        ),
        sheet(Plot("away", Point(10, 10)), None, None, None),
    ]
    page = render_html(rows, {"x": {"name": "Hansen", "url": "https://example.org/<x>"}})
    assert page.startswith("<!DOCTYPE html>")
    for loader in ("<script", "src=", "href=", "url(", "@import", "<link"):
        assert loader not in page
    assert "<b>late</b>" not in page and "&lt;b&gt;late&lt;/b&gt;" in page
    assert page.index("&lt;b&gt;late") < page.index(">calm<") < page.index(">away<")
    assert "Check first" in page and "Not screened" in page
    assert 'class="num after">0.4<' in page
    assert "https://example.org/&lt;x&gt;" in page


def test_report_marks_2020_loss_for_a_no_radar_check_and_sorts_ids_naturally():
    unwatched = {
        "radar cells": 2,
        "watched forest cells": 0,
        "flagged cells": 0,
        "season": -1,
        "clear look": False,
    }
    row = sheet(Plot("feature-10", Point(-55.4, -7.4)), PARA, unwatched, {**NO_LOSS, "2020": 1.2})
    assert row["status"] == LOSS_NO_RADAR
    assert step_for(row) == UNWATCHED_LOSS_STEP
    page = render_html([row], {})
    assert 'class="num after">1.2<' in page
    assert sorted(["feature-10", "feature-2"], key=natural_key) == ["feature-2", "feature-10"]


def test_report_words_match_the_viewer():
    from pathlib import Path

    from understory_core.plot_screener import GROUPS

    viewer = (Path(__file__).resolve().parents[3] / "apps/viewer/src/plot-screen.ts").read_text()
    flat = " ".join(viewer.split())
    for name, _, statuses, step in GROUPS:
        assert f"'{name}'" in flat
        assert step in flat
        for status in statuses:
            assert f"'{status}'" in flat
    assert UNWATCHED_LOSS_STEP in flat


def test_a_bow_tie_polygon_is_repaired_not_screened_as_zero_area(tmp_path):
    ring = [[-55.5, -7.5], [-55.49, -7.49], [-55.49, -7.5], [-55.5, -7.49], [-55.5, -7.5]]
    path = _write(
        tmp_path,
        [
            {
                "type": "Feature",
                "properties": {"id": "bow"},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        ],
    )
    (plot,) = read_plots(path)
    assert plot.geometry.is_valid
    area = plot_area_ha(plot.geometry)
    assert area is not None and area > 0
    # Loss must never be scaled to zero by a degenerate area.
    loss = {**NO_LOSS, "2021": 1.62}
    assert cap_to_area(loss, 0.0) == loss


def test_a_ring_that_encloses_nothing_is_refused(tmp_path):
    flat = [[-55.5, -7.5], [-55.4, -7.5], [-55.5, -7.5], [-55.5, -7.5]]
    path = _write(
        tmp_path,
        [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {"type": "Polygon", "coordinates": [flat]},
            }
        ],
    )
    with pytest.raises(ValueError, match="feature 1"):
        read_plots(path)


def test_a_point_on_the_tile_edge_is_screened_on_the_last_cell():
    for point in (Point(-55.0, -7.5), Point(-55.5, -8.0)):
        assert site_for(point, {"p": PARA}) is PARA
        mask = plot_cells(footprint(point, PARA), PARA, (1200, 1200))
        assert mask.sum() == 1


def test_natural_key_takes_superscripts_as_text():
    assert natural_key("lot²") == ["lot²"]
    assert sorted(["a10", "a2", "a1²"], key=natural_key) == ["a1²", "a2", "a10"]


def test_markdown_keeps_a_pipe_in_a_plot_id_inside_its_cell():
    row = sheet(Plot("farm|12", Point(0.0, 0.0)), None, None, None)
    text = render_sheets([row], {})
    table_row = next(line for line in text.splitlines() if line.startswith("| farm"))
    assert table_row.count(" | ") == 3


def test_csv_carries_the_reason_and_later_loss(tmp_path):
    row = {
        **sheet(Plot("p1", Point(-55.5, -7.5)), PARA, None, None),
        "status": "study tile could not be read",
        "reason": "no-coherence-fall",
    }
    path = tmp_path / "plots.csv"
    write_csv([row], path)
    header, values = path.read_text().splitlines()[:2]
    assert "reason" in header and "Hansen loss after 2020" in header
    assert "no-coherence-fall" in values


def test_one_tile_failing_to_load_keeps_the_other_plots(monkeypatch):
    import understory_core.plot_screener as screener
    import understory_core.s2_cloud as s2_cloud
    import understory_core.two_signal_sequential as two_signal
    from understory_core.plot_screener import UNREADABLE, screen

    forest = np.ones((1200, 1200), bool)
    monkeypatch.setattr(
        two_signal,
        "site_signals",
        lambda site: {"forest": forest, "stable": forest, "signals": None},
    )
    monkeypatch.setattr(
        "understory_core.plot_watch.first_flags",
        lambda signals, forest, stable: np.full(forest.shape, -1),
    )

    def no_cloud(site):
        raise OSError("cloud record unavailable")

    monkeypatch.setattr(s2_cloud, "site_cloud", no_cloud)
    rows = screen(
        [Plot("a", Point(-55.5, -7.5)), Plot("far", Point(10.0, 10.0))], {PARA.name: PARA}
    )
    by_id = {r["plot"]: r for r in rows}
    assert by_id["a"]["status"] == UNREADABLE and "cloud record" in by_id["a"]["reason"]
    assert by_id["far"]["status"] == OUTSIDE
    assert screener.UNREADABLE == UNREADABLE


def test_a_tile_with_no_standing_forest_cannot_set_a_cutoff(monkeypatch):
    import understory_core.two_signal_sequential as two_signal
    from understory_core.plot_screener import UNREADABLE, screen

    nothing = np.zeros((1200, 1200), bool)
    monkeypatch.setattr(
        two_signal,
        "site_signals",
        lambda site: {"forest": nothing, "stable": nothing, "signals": None},
    )
    rows = screen([Plot("a", Point(-55.5, -7.5))], {PARA.name: PARA})
    assert rows[0]["status"] == UNREADABLE and "no standing forest" in rows[0]["reason"]


def test_loss_years_come_from_the_newest_release():
    from understory_core.plot_screener import LOSS_BANDS, hansen_url

    assert hansen_url(PARA).endswith("GFC-2025-v1.13/Hansen_GFC-2025-v1.13_lossyear_00N_060W.tif")
    assert loss_hectares(np.array([[24, 25]]), np.ones((1, 2), bool), 0.1)["2022-2025"] == 0.2
    # Every loss year in the release falls in exactly one band.
    years = [y for lo, hi in LOSS_BANDS.values() for y in range(lo, hi + 1)]
    assert years == list(range(1, 26))


def test_a_tile_whose_signals_fail_to_load_marks_only_its_plots(monkeypatch):
    import understory_core.two_signal_sequential as two_signal
    from understory_core.plot_screener import UNREADABLE, screen

    def timeout(site):
        raise OSError("read timed out")

    monkeypatch.setattr(two_signal, "site_signals", timeout)
    rows = screen([Plot("a", Point(-55.5, -7.5))], {PARA.name: PARA})
    assert rows[0]["status"] == UNREADABLE and "timed out" in rows[0]["reason"]


def test_a_bug_in_a_tile_is_not_reported_as_unreadable(monkeypatch):
    import understory_core.two_signal_sequential as two_signal
    from understory_core.plot_screener import screen

    def bug(site):
        raise KeyError("clear")

    monkeypatch.setattr(two_signal, "site_signals", bug)
    with pytest.raises(KeyError):
        screen([Plot("a", Point(-55.5, -7.5))], {PARA.name: PARA})


def test_a_tiny_plot_caps_its_loss_at_its_unrounded_area():
    from understory_core.plot_screener import _geodesic_ha

    tiny = box(-55.5, -7.5, -55.49995, -7.49995)  # about 30 m2
    assert plot_area_ha(tiny) == 0.0
    raw = _geodesic_ha(tiny)
    assert raw is not None and 0 < raw < 0.005
    capped = cap_to_area({**NO_LOSS, "2021": 0.08}, raw)
    assert sum(capped.values()) <= 0.01


def test_a_repaired_outline_is_marked_in_every_output(tmp_path):
    ring = [[-55.5, -7.5], [-55.49, -7.49], [-55.49, -7.5], [-55.5, -7.49], [-55.5, -7.5]]
    path = _write(
        tmp_path,
        [
            {
                "type": "Feature",
                "properties": {"id": "bow"},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        ],
    )
    (plot,) = read_plots(path)
    assert plot.repaired
    row = sheet(plot, None, None, None)
    assert row["outline repaired"] is True
    assert "Outline repaired" in render_html([row], {})
    write_csv([row], tmp_path / "plots.csv")
    header, values = (tmp_path / "plots.csv").read_text().splitlines()[:2]
    assert header.endswith("outline repaired") and values.endswith("yes")


def test_markdown_escapes_a_backslash_before_a_pipe():
    row = sheet(Plot("farm\\|12", Point(0.0, 0.0)), None, None, None)
    table_row = next(
        line for line in render_sheets([row], {}).splitlines() if line.startswith("| farm")
    )
    assert table_row.count(" | ") == 3
    assert "farm\\\\\\|12" in table_row


def test_csv_leaves_missing_values_empty(tmp_path):
    row = sheet(Plot("far", Point(10.0, 10.0)), None, None, None)
    write_csv([row], tmp_path / "plots.csv")
    values = (tmp_path / "plots.csv").read_text().splitlines()[1]
    assert "–" not in values

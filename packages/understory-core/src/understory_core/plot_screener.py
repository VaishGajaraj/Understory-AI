"""Screen a buyer's plot file: one sheet per plot for an EUDR due-diligence check.

``docs/PILOT_EUDR.md`` describes a pilot for an EU operator or trader that
must show its plots were not cleared after 31 December 2020. This module is
the piece that report named as missing: it reads the buyer's plot file
(GeoJSON points or polygons, as the EUDR geolocation rules ask for) and
writes, for each plot,

- the area of each Hansen loss year inside the plot, read at the map's own
  30 m resolution;
- whether the 2020 radar watch flagged any of the plot's watched forest, and
  in which season (``plot_watch``: cut-off set so 1 % of the forest that
  stood through 2020 is flagged);
- whether Sentinel-2 had a clear look over a flagged cell between the end of
  that season and 31 December 2020 (``optical_wait``);
- one of four plain statuses, as named in the pilot report.

A point stands for the ~90 m radar cell that holds it, because the EUDR
allows a single point for a plot under 4 ha and the plot's true outline is
not known. Only plots inside the twelve study tiles can be screened, because
the 2020 Sentinel-2 cloud counts exist only there; any other plot is listed
as outside the screened tiles, not dropped.

Nothing here makes up plots or values: every number comes from the public
GSSIC coherence, Hansen Global Forest Change and Sentinel-2 L2A products the
other studies read.
"""

from __future__ import annotations

import csv
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import Point, box, mapping, shape
from shapely.geometry.base import BaseGeometry

from understory_core.public_coherence import TILE_PX, Site

logger = logging.getLogger(__name__)

NO_CHANGE = "no change seen in 2020"
CHANGE = "change seen in 2020"
CHECK = "loss after 2020, change seen in 2020: check"
RADAR_ONLY = "change seen in 2020, no clear 2020 image: radar only"
NO_FOREST = "no watched forest in the plot"
LOSS_NO_RADAR = "Hansen loss in 2020 or later, no radar change: check"
UNREADABLE = "study tile could not be read"
OUTSIDE = "outside the screened tiles"
STATUSES = (NO_CHANGE, CHANGE, CHECK, RADAR_ONLY, LOSS_NO_RADAR, NO_FOREST, UNREADABLE, OUTSIDE)

SEASONS = ("spring", "summer", "fall")
LOSS_BANDS = {"2001-2019": (1, 19), "2020": (20, 20), "2021": (21, 21), "2022-2025": (22, 25)}
AFTER_CUTOFF = ("2021", "2022-2025")  # loss after the EUDR cut-off of 31 December 2020
# The study tiles' 2020 answer key stays on v1.11, which every published result
# used. Screening a plot needs the years since, so it reads the newest release.
LOSS_VERSION = "GFC-2025-v1.13"
LOSS_SOURCE = {
    "name": "Global Forest Change 2000-2025 v1.13, loss year (read inside each plot)",
    "citation": "Hansen et al. 2013, Science 342:850, doi:10.1126/science.1244693",
    "license": "CC BY 4.0",
    "url": f"https://storage.googleapis.com/earthenginepartners-hansen/{LOSS_VERSION}",
}
HANSEN_PIXEL_DEG = 0.00025  # 1/4000 degree (about 0.9 arcsecond) Hansen grid
GEOMETRY_TYPES = ("Point", "Polygon", "MultiPolygon")


@dataclass(frozen=True)
class Plot:
    """One plot from the buyer's file."""

    plot_id: str
    geometry: BaseGeometry
    # True when the file's outline crossed itself and was split into valid
    # parts: the screened shape differs from what the supplier declared.
    repaired: bool = False


def read_plots(path: Path) -> list[Plot]:
    """Plots from a GeoJSON FeatureCollection; ids from ``id``/``plot_id`` or the feature order."""
    data = json.loads(Path(path).read_text())
    if data.get("type") != "FeatureCollection":
        raise ValueError("the plot file must be a GeoJSON FeatureCollection")
    plots = []
    for i, feature in enumerate(data.get("features", []), start=1):
        geometry = feature.get("geometry") or {}
        if geometry.get("type") not in GEOMETRY_TYPES:
            raise ValueError(f"feature {i}: geometry must be one of {', '.join(GEOMETRY_TYPES)}")
        props = feature.get("properties") or {}
        given = [props.get("id"), props.get("plot_id"), feature.get("id")]
        plot_id = next((str(v) for v in given if v not in (None, "")), f"feature-{i}")
        declared = shape(geometry)
        fixed = _repaired(declared, i)
        plots.append(Plot(plot_id, fixed, repaired=fixed is not declared))
    ids = [p.plot_id for p in plots]
    if len(set(ids)) != len(ids):
        raise ValueError("plot ids must be unique")
    return plots


def _repaired(geometry: BaseGeometry, index: int) -> BaseGeometry:
    """A valid geometry: hand-drawn rings that cross themselves are repaired.

    A bow-tie ring's signed lobes cancel, so its area reads as 0 and every
    loss band would be scaled away. ``make_valid`` splits it into its real
    parts; a ring that collapses to a line or nothing is refused, by feature.
    """
    if geometry.is_valid:
        return geometry
    from shapely import make_valid
    from shapely.geometry import MultiPolygon, Polygon

    fixed = make_valid(geometry)
    parts = [g for g in getattr(fixed, "geoms", [fixed]) if isinstance(g, Polygon | MultiPolygon)]
    polygons = [p for g in parts for p in (g.geoms if isinstance(g, MultiPolygon) else [g])]
    polygons = [p for p in polygons if not p.is_empty and p.area > 0]
    if not polygons:
        raise ValueError(f"feature {index}: the polygon encloses no area once repaired")
    logger.warning(
        "feature %d: self-intersecting polygon repaired into %d part(s)", index, len(polygons)
    )
    return polygons[0] if len(polygons) == 1 else MultiPolygon(polygons)


def plot_area_ha(geometry: BaseGeometry) -> float | None:
    """Geodesic area of a polygon in hectares (2 decimals, for display); None for a point."""
    raw = _geodesic_ha(geometry)
    return None if raw is None else round(raw, 2)


def _geodesic_ha(geometry: BaseGeometry) -> float | None:
    """Unrounded geodesic area in hectares; None for a point."""
    if isinstance(geometry, Point):
        return None
    from pyproj import Geod
    from shapely.geometry import MultiPolygon, Polygon
    from shapely.geometry.polygon import orient

    # Geod adds signed ring areas, so rings drawn in mixed directions would cancel;
    # orient each part (outer ring counter-clockwise, holes clockwise) first.
    parts = list(geometry.geoms) if isinstance(geometry, MultiPolygon) else [geometry]
    geod = Geod(ellps="WGS84")
    total = 0.0
    for part in parts:
        if isinstance(part, Polygon):
            area, _ = geod.geometry_area_perimeter(orient(part, sign=1.0))
            total += area
    return abs(total) / 1e4


def site_for(geometry: BaseGeometry, sites: dict[str, Site]) -> Site | None:
    """The study tile that holds the whole plot, if any."""
    for site in sites.values():
        tile = box(*site.bounds)
        # A point on a tile edge is still on the tile; contains() excludes it.
        if tile.covers(geometry) if isinstance(geometry, Point) else tile.contains(geometry):
            return site
    return None


def footprint(geometry: BaseGeometry, site: Site) -> BaseGeometry:
    """The area screened: the polygon itself, or the radar cell that holds a point."""
    if not isinstance(geometry, Point):
        return geometry
    step = site.transform.a
    last = TILE_PX - 1  # a point on the east or south edge maps to the last cell
    col = min(int((geometry.x - site.lon_left) / step), last)
    row = min(int((site.lat_top - geometry.y) / step), last)
    west = site.lon_left + col * step
    north = site.lat_top - row * step
    return box(west, north - step, west + step, north)


def plot_cells(area: BaseGeometry, site: Site, shape_px: tuple[int, int]) -> np.ndarray:
    """Radar cells the screened area touches."""
    from rasterio.features import geometry_mask

    return geometry_mask(
        [mapping(area)], out_shape=shape_px, transform=site.transform, all_touched=True, invert=True
    )


def pixel_hectares(latitude: float) -> float:
    """Area of one Hansen pixel at a latitude, in hectares."""
    from understory_core.geodesy import degree_size_meters

    dy, dx = degree_size_meters(latitude)
    return HANSEN_PIXEL_DEG * dy * HANSEN_PIXEL_DEG * dx / 1e4


def loss_hectares(years: np.ndarray, inside: np.ndarray, pixel_ha: float) -> dict[str, float]:
    """Hectares of Hansen loss in each band of years among the pixels ``inside`` the plot."""
    out = {}
    values = years[inside]
    for name, (lo, hi) in LOSS_BANDS.items():
        out[name] = round(float(((values >= lo) & (values <= hi)).sum()) * pixel_ha, 2)
    return out


def covering_window(bounds: tuple[float, float, float, float], transform: Any) -> Any:
    """The pixel window that covers ``bounds`` completely (floor the start, ceil the end)."""
    import math

    from rasterio.windows import Window, from_bounds

    w = from_bounds(*bounds, transform=transform)
    col0, row0 = math.floor(w.col_off + 1e-9), math.floor(w.row_off + 1e-9)
    col1 = math.ceil(w.col_off + w.width - 1e-9)
    row1 = math.ceil(w.row_off + w.height - 1e-9)
    return Window(col0, row0, max(col1 - col0, 1), max(row1 - row0, 1))  # type: ignore[call-arg]


def hansen_url(site: Site) -> str:
    """The Hansen lossyear tile that holds a study site."""
    from understory_core.public_coherence import hansen_tile

    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    return f"{LOSS_SOURCE['url']}/Hansen_{LOSS_VERSION}_lossyear_{tile}.tif"


def read_loss_years(area: BaseGeometry, src: Any) -> dict[str, float]:
    """Hansen loss hectares by band inside the screened area, read at 30 m from open ``src``."""
    from rasterio.features import geometry_mask

    window = covering_window(area.bounds, src.transform)
    years = src.read(1, window=window, boundless=True, fill_value=0)
    transform = src.window_transform(window)
    inside = geometry_mask([mapping(area)], out_shape=years.shape, transform=transform, invert=True)
    if not inside.any():  # a sliver that holds no pixel centre
        inside = geometry_mask(
            [mapping(area)],
            out_shape=years.shape,
            transform=transform,
            invert=True,
            all_touched=True,
        )
    loss = loss_hectares(years, inside, pixel_hectares(area.centroid.y))
    # The unrounded area: a plot under ~50 m2 rounds to 0.00 ha but must still
    # cap its loss at its own size.
    return cap_to_area(loss, _geodesic_ha(area))


def cap_to_area(loss: dict[str, float], area_ha: float | None) -> dict[str, float]:
    """Scale the loss bands down if whole touched pixels add up to more than the plot."""
    total = sum(loss.values())
    # An area of exactly 0 means an empty geometry, not that nothing was lost.
    if area_ha is None or area_ha <= 0 or total <= area_ha or total == 0:
        return loss
    return {band: round(ha * area_ha / total, 2) for band, ha in loss.items()}


def loss_after_cutoff(loss: dict[str, float]) -> float:
    """Hectares of Hansen loss after 31 December 2020."""
    return sum(loss[band] for band in AFTER_CUTOFF)


def classify(season: int, clear_look: bool, loss: dict[str, float]) -> str:
    """The plot's status from its first 2020 alert season (-1 if none) and what followed."""
    if season < 0:
        return LOSS_NO_RADAR if loss["2020"] + loss_after_cutoff(loss) > 0 else NO_CHANGE
    if loss_after_cutoff(loss) > 0:
        return CHECK
    if not clear_look:
        return RADAR_ONLY
    return CHANGE


def screen_cells(
    cells: np.ndarray, forest: np.ndarray, first: np.ndarray, wait: np.ndarray
) -> dict[str, Any]:
    """Radar and Sentinel-2 facts for one plot's cells.

    ``first`` is the season (0-2) each cell was first flagged in, -1 if never,
    and ``wait`` the months to the first clear look after it, -1 if none
    by 31 December (``optical_wait.months_to_clear``).
    """
    watched = cells & forest
    flagged = watched & (first >= 0)
    season = int(first[flagged].min()) if flagged.any() else -1
    return {
        "radar cells": int(cells.sum()),
        "watched forest cells": int(watched.sum()),
        "flagged cells": int(flagged.sum()),
        "season": season,
        "clear look": bool((wait[flagged] >= 1).any()),
    }


def sheet(plot: Plot, site: Site | None, facts: dict[str, Any] | None, loss: dict | None) -> dict:
    """One plot's row: what was read and its status."""
    row: dict[str, Any] = {
        "plot": plot.plot_id,
        "geometry": plot.geometry.geom_type,
        "area ha": plot_area_ha(plot.geometry),
        "site": site.name if site else None,
    }
    if plot.repaired:
        row["outline repaired"] = True
    if site is None or facts is None or loss is None:
        return {**row, "status": OUTSIDE}
    season = facts["season"]
    row.update(
        {
            "radar cells": facts["radar cells"],
            "watched forest cells": facts["watched forest cells"],
            "flagged cells": facts["flagged cells"],
            "first 2020 alert": SEASONS[season] if season >= 0 else None,
            "clear Sentinel-2 look by 31 December 2020": (
                facts["clear look"] if season >= 0 else None
            ),
            "Hansen loss ha": loss,
            "Hansen loss after 2020": loss_after_cutoff(loss) > 0,
        }
    )
    if facts["watched forest cells"] == 0:
        # No radar here, so the loss map alone decides whether it needs a look.
        later = loss["2020"] + loss_after_cutoff(loss)
        row["status"] = LOSS_NO_RADAR if later > 0 else NO_FOREST
    else:
        row["status"] = classify(season, facts["clear look"], loss)
    return row


def screen(plots: list[Plot], sites: dict[str, Site]) -> list[dict]:
    """Sheets for every plot, reading each study tile once."""
    from understory_core.optical_wait import months_to_clear
    from understory_core.plot_watch import first_flags
    from understory_core.s2_cloud import site_cloud
    from understory_core.two_signal_sequential import site_signals

    placed = [(plot, site_for(plot.geometry, sites)) for plot in plots]
    by_site: dict[str, list[Plot]] = {}
    for plot, site in placed:
        if site is not None:
            by_site.setdefault(site.name, []).append(plot)
    import rasterio

    from understory_core.public_coherence import _vsicurl

    rows: dict[str, dict] = {}

    def unreadable(members: list[Plot], site: Site, reason: str) -> None:
        for plot in members:
            rows[plot.plot_id] = {
                **sheet(plot, site, None, None),
                "status": UNREADABLE,
                "reason": reason,
            }

    for name, members in by_site.items():
        site = sites[name]
        # A tile whose data fail to load (network, HTTP, raster read) marks
        # only its own plots unreadable; other tiles' plots are still
        # screened. Only I/O errors are caught, so a bug still fails loudly.
        try:
            data = site_signals(site)
            if "status" in data:  # list the tile's plots with the reason
                unreadable(members, site, data["status"])
                continue
            forest = data["forest"]
            if not data["stable"].any():
                unreadable(members, site, "no standing forest to set the radar cut-off on")
                continue
            first = first_flags(data["signals"], forest, data["stable"])
            wait = months_to_clear(first, site_cloud(site)["clear"])
            src = rasterio.open(_vsicurl(hansen_url(site)))
        except OSError as error:
            logger.warning("%s: tile could not be read: %s", name, error)
            unreadable(members, site, f"{type(error).__name__}: {error}")
            continue
        with src:
            for plot in members:
                area = footprint(plot.geometry, site)
                try:
                    loss = read_loss_years(area, src)
                except OSError as error:  # one plot's loss-map read; the rest go on
                    unreadable([plot], site, f"{type(error).__name__}: {error}")
                    continue
                facts = screen_cells(plot_cells(area, site, forest.shape), forest, first, wait)
                rows[plot.plot_id] = sheet(plot, site, facts, loss)
    return [rows.get(p.plot_id) or sheet(p, None, None, None) for p, _ in placed]


def _cell(value: Any) -> str:
    if value is None:
        return "–"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def _md(value: Any) -> str:
    """Text from the buyer's file made safe for one Markdown table cell or line.

    Backslashes first, so an id's own backslash cannot un-escape the pipe;
    line breaks become spaces one for one, so distinct ids stay distinct.
    """
    text = str(value).replace("\\", "\\\\").replace("|", "\\|")
    return text.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def render_sheets(rows: list[dict], sources: dict[str, dict[str, str]]) -> str:
    """The per-plot sheets as Markdown: a summary table, then one section per plot."""
    lines = [
        "# Plot screen",
        "",
        "Each plot was checked against the 2020 radar watch, the Hansen loss year map (to 2025) "
        "and Sentinel-2 cloud-free looks. Statuses are a second opinion for a reviewer, not a "
        "compliance decision.",
        "",
        "| Plot | Status | Hansen loss 2020 ha | Hansen loss after 2020 |",
        "|---|---|---|---|",
    ]
    for r in rows:
        loss = r.get("Hansen loss ha")
        in_2020 = _cell(loss["2020"] if loss else None)
        after = _cell(r.get("Hansen loss after 2020"))
        lines.append(f"| {_md(r['plot'])} | {r['status']} | {in_2020} | {after} |")
    for r in rows:
        lines += ["", f"## Plot {_md(r['plot'])}", ""]
        for key, value in r.items():
            if key == "plot":
                continue
            if key == "Hansen loss ha":
                value = ", ".join(f"{band}: {ha} ha" for band, ha in value.items())
            lines.append(f"- **{key}:** {_md(_cell(value))}")
    lines += ["", "## Sources", ""]
    for source in sources.values():
        parts = [source.get("name", ""), source.get("citation", ""), source.get("url", "")]
        lines.append("- " + "; ".join(part for part in parts if part))
    return "\n".join(lines) + "\n"


# What a reviewer does next, most urgent first. The viewer (apps/viewer,
# plot-screen.ts) uses the same groups and words; keep the two in step.
GROUPS: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    (
        "Check first",
        "#b3473a",
        (CHECK, LOSS_NO_RADAR),
        "Review this plot before accepting it: the loss map and the radar disagree, or both "
        "point to clearing after the cut-off.",
    ),
    (
        "Radar only",
        "#b7791f",
        (RADAR_ONLY,),
        "Radar saw change in 2020 and no clear optical image confirms it. Ask the supplier "
        "for evidence or wait for an image.",
    ),
    (
        "Change seen",
        "#8a7a1c",
        (CHANGE,),
        "Radar saw change in 2020 and a clear image exists. Check the 2020 image before deciding.",
    ),
    (
        "No change",
        "#2f7d4f",
        (NO_CHANGE,),
        "The radar saw no change in 2020 and the loss map shows no loss from 2020 to 2025. "
        "Both miss some clearing, so this lowers the risk but does not prove the plot is clean.",
    ),
    (
        "Loss map only",
        "#3f6f95",
        (NO_FOREST,),
        "The radar does not watch this ground (under 70 % canopy in 2000, cleared before "
        "2020, or no radar data here). The loss map shows no loss from 2020 to 2025; rely on "
        "it and your usual checks.",
    ),
    (
        "Not screened",
        "#6b7280",
        (UNREADABLE, OUTSIDE),
        "This plot was not screened. Use your usual checks.",
    ),
)


UNWATCHED_LOSS_STEP = (
    "The radar does not watch this plot, and the loss map shows loss in 2020 or later. "
    "Review it before accepting."
)


def step_for(row: dict[str, Any]) -> str:
    """What a reviewer should do with this plot, in plain words."""
    if row["status"] == LOSS_NO_RADAR and row.get("watched forest cells") == 0:
        return UNWATCHED_LOSS_STEP
    return GROUPS[group_of(row["status"])][3]


def natural_key(value: Any) -> list[Any]:
    """Sort key that puts feature-2 before feature-10."""
    # The split keeps the digit runs at odd positions; isdigit() would also
    # accept characters like "²" that int() refuses.
    return [int(part) if i % 2 else part for i, part in enumerate(re.split(r"(\d+)", str(value)))]


def group_of(status: str) -> int:
    """Index in ``GROUPS`` of the group a status belongs to."""
    for i, (_, _, statuses, _) in enumerate(GROUPS):
        if status in statuses:
            return i
    raise ValueError(f"unknown status: {status}")


def render_html(rows: list[dict], sources: dict[str, dict[str, str]]) -> str:
    """One self-contained page a reviewer can open or print: summary, then plots by urgency.

    No scripts, fonts or images are loaded, so the page opens offline and
    holds nothing but what the screen read. Every value is escaped.
    """
    from html import escape

    def e(value: Any) -> str:
        return escape(_cell(value))

    ordered = sorted(rows, key=lambda r: (group_of(r["status"]), natural_key(r["plot"])))
    counts = [sum(group_of(r["status"]) == i for r in rows) for i in range(len(GROUPS))]
    cards = "".join(
        f'<div class="card" style="border-color:{color}"><div class="n">{n}</div>'
        f'<div class="label" style="color:{color}">{escape(name)}</div></div>'
        for (name, color, _, _), n in zip(GROUPS, counts, strict=True)
        if n
    )
    body_rows = []
    for r in ordered:
        name, color, _, _ = GROUPS[group_of(r["status"])]
        step = step_for(r)
        loss = r.get("Hansen loss ha")
        # Red marks the loss behind a check: after 2020, and 2020 too when no radar saw it.
        red = AFTER_CUTOFF + (("2020",) if r["status"] == LOSS_NO_RADAR else ())
        shape = "point" if r.get("geometry") == "Point" else e(r.get("area ha")) + " ha"
        cells = (
            f"{e(r.get('flagged cells'))} of {e(r.get('watched forest cells'))}"
            if "watched forest cells" in r
            else "–"
        )
        loss_cells = ""
        for band in LOSS_BANDS:
            late = band in red and bool(loss and loss[band])
            css = "num after" if late else "num"
            loss_cells += f'<td class="{css}">{e(loss[band] if loss else None)}</td>'
        body_rows.append(
            f'<tr><td class="id">{e(r["plot"])}</td>'
            f'<td><span class="pill" style="border-color:{color};color:{color}">{escape(name)}'
            f'</span><div class="status">{e(r["status"])}</div>'
            f'<div class="step">{escape(step)}</div>'
            + (f'<div class="reason">Reason: {e(r["reason"])}</div>' if r.get("reason") else "")
            + (
                '<div class="reason">Outline repaired: the ring crossed itself and was '
                "split into valid parts</div>"
                if r.get("outline repaired")
                else ""
            )
            + f'</td><td>{e(r.get("site"))}</td><td class="num">{shape}</td>'
            f'<td class="num">{cells}</td><td>{e(r.get("first 2020 alert"))}</td>'
            f"<td>{e(r.get('clear Sentinel-2 look by 31 December 2020'))}</td>{loss_cells}</tr>"
        )
    source_items = "".join(
        "<li>"
        + escape("; ".join(x for x in (s.get("name", ""), s.get("citation", "")) if x))
        + (f" &middot; {escape(s['url'])}" if s.get("url") else "")
        + "</li>"
        for s in sources.values()
    )
    band_heads = "".join(f'<th class="num">Hansen loss {escape(b)} (ha)</th>' for b in LOSS_BANDS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plot screen</title>
<style>
  body {{ font: 14px/1.45 system-ui, sans-serif; color: #1f2933; margin: 32px; max-width: 1200px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .lede {{ color: #52606d; margin: 0 0 20px; max-width: 760px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 24px; }}
  .card {{ border: 1px solid; border-left-width: 5px; border-radius: 6px; padding: 10px 16px;
    min-width: 120px; }}
  .card .n {{ font-size: 24px; font-weight: 600; }}
  .card .label {{ font-weight: 600; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ text-align: left; vertical-align: top; padding: 8px 10px;
    border-bottom: 1px solid #e4e7eb; }}
  th {{ font-size: 12px; color: #52606d; font-weight: 600; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .after {{ color: #b3473a; font-weight: 600; }}
  .id {{ font-weight: 600; white-space: nowrap; }}
  .pill {{ display: inline-block; border: 1px solid; border-radius: 999px; padding: 1px 8px;
    font-size: 12px; font-weight: 600; }}
  .status {{ color: #52606d; font-size: 12px; margin-top: 4px; }}
  .step {{ margin-top: 4px; }}
  .reason {{ color: #b7791f; font-size: 12px; }}
  footer {{ margin-top: 28px; color: #52606d; font-size: 12px; }}
  @media print {{ body {{ margin: 12mm; }} tr {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<h1>Plot screen</h1>
<p class="lede">{len(rows)} {"plot" if len(rows) == 1 else "plots"}, checked against the 2020
Sentinel-1 radar watch, the Hansen loss year map (to 2025) and cloud-free Sentinel-2
images. Plots are listed most urgent first. Statuses are a second opinion for a reviewer, not a
compliance decision. EUDR cut-off: 31 December 2020.</p>
<div class="cards">{cards}</div>
<table>
<thead><tr><th>Plot</th><th>What to do</th><th>Site</th><th class="num">Size</th>
<th class="num">Radar cells flagged of watched</th><th>First 2020 radar alert</th>
<th>Clear image by 31 Dec 2020</th>{band_heads}</tr></thead>
<tbody>
{"".join(body_rows)}
</tbody>
</table>
<footer><p>Red marks the loss behind a check: after 2020, and 2020 too when the radar saw no
change. A point plot is screened as the ~90 m radar cell that holds it.</p>
<p>Sources:</p><ul>{source_items}</ul></footer>
</body>
</html>
"""


def flat_row(row: dict[str, Any]) -> dict[str, Any]:
    """A sheet with its loss bands as their own keys (the GeoJSON properties)."""
    out = {k: v for k, v in row.items() if k != "Hansen loss ha"}
    loss = row.get("Hansen loss ha")
    for band in LOSS_BANDS:
        out[f"Hansen loss {band} ha"] = loss[band] if loss else None
    return out


def to_geojson(plots: list[Plot], rows: list[dict], sources: dict[str, Any]) -> dict[str, Any]:
    """The screen as a FeatureCollection: each plot's own outline with its sheet.

    This is the file the viewer's plot-screen view reads, so a reviewer sees
    the buyer's plots on a map coloured by status. It carries the buyer's own
    geometry and belongs to the buyer: do not commit a screen of real plots.
    """
    by_id = {r["plot"]: r for r in rows}
    return {
        "type": "FeatureCollection",
        "properties": {"statuses": list(STATUSES), "sources": sources},
        "features": [
            {
                "type": "Feature",
                "id": plot.plot_id,
                "geometry": mapping(plot.geometry),
                "properties": flat_row(by_id[plot.plot_id]),
            }
            for plot in plots
        ],
    }


def write_csv(rows: list[dict], path: Path) -> None:
    """One row per plot, with the loss bands as their own columns."""
    columns = [
        "plot",
        "status",
        "reason",
        "site",
        "geometry",
        "area ha",
        "radar cells",
        "watched forest cells",
        "flagged cells",
        "first 2020 alert",
        "clear Sentinel-2 look by 31 December 2020",
        *(f"Hansen loss {band} ha" for band in LOSS_BANDS),
        "Hansen loss after 2020",
        "outline repaired",
    ]
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for r in rows:
            flat = {k: _csv_cell(r.get(k)) for k in columns}
            for band in LOSS_BANDS:
                loss = r.get("Hansen loss ha")
                flat[f"Hansen loss {band} ha"] = _csv_cell(loss[band] if loss else None)
            writer.writerow(flat)


def _csv_cell(value: Any) -> str:
    """A spreadsheet cell: empty for no value, so a filter on yes/no stays clean."""
    return "" if value is None else _cell(value)


def main(argv: list[str] | None = None) -> int:
    """Screen a plot file and write per-plot sheets (HTML report, Markdown, CSV, JSON, GeoJSON)."""
    import argparse

    from understory_core.pilot_report import SITE_INFO
    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-screen-plots", description=main.__doc__)
    parser.add_argument("plots", type=Path, help="GeoJSON FeatureCollection of points or polygons")
    parser.add_argument("--out", type=Path, required=True, help="folder for the sheets")
    args = parser.parse_args(argv)
    study = {name: SITES[name] for name in SITE_INFO}
    plots = read_plots(args.plots)
    rows = screen(plots, study)
    sources = {**SOURCES, "plot_loss": LOSS_SOURCE, "cloud": SOURCE}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "plots.json").write_text(
        json.dumps({"plots": rows, "sources": sources}, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(rows, args.out / "plots.csv")
    (args.out / "plots.geojson").write_text(
        json.dumps(to_geojson(plots, rows, sources), indent=2) + "\n", encoding="utf-8"
    )
    (args.out / "plots.md").write_text(render_sheets(rows, sources), encoding="utf-8")
    (args.out / "plots.html").write_text(render_html(rows, sources), encoding="utf-8")
    counts = {s: sum(r["status"] == s for r in rows) for s in STATUSES}
    print(json.dumps({k: v for k, v in counts.items() if v}, indent=2))
    print(f"wrote {args.out}/plots.html, plots.md, plots.csv, plots.json, plots.geojson")
    return 0

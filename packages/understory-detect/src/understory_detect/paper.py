"""Paper packaging: figures drawn from benchmark reports, and Croissant metadata.

Every figure here reads machine-generated reports and nothing else. No
detector runs, no stack opens, no number is typed in. A figure that cannot
find its report is listed as missing rather than drawn from a guess, and
each figure ships with the CSV of exactly the values it plots plus the
sha256 of every report it read, so a reviewer can check a bar against its
source without rerunning anything.

Figures are plain SVG written by hand: no plotting dependency, and the same
reports give byte-identical files on every machine.

Usage:
    uv run understory-paper figures --benchmarks benchmarks --out paper/figures
    uv run understory-paper croissant --benchmarks benchmarks --out paper/croissant.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import yaml

# Static, light-mode figures for print. Categorical slots 1-3 of the reference
# palette, which validate for every pair at once; text in text inks, never in
# a series colour; identity always carried by a legend or a direct label too.
SURFACE = "#ffffff"
TEXT = "#191919"
TEXT_MUTED = "#666666"
GRID = "#e5e5e5"
AXIS = "#b3b3b3"
SERIES = ("#257de0", "#f47230", "#00b894")
FONT = "font-family='Helvetica, Arial, sans-serif'"


def _num(value: float) -> str:
    """Fixed formatting so the same report always gives the same bytes."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def nice_ticks(lo: float, hi: float, target: int = 4) -> list[float]:
    """Round tick values covering [lo, hi], about ``target`` intervals."""
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / target
    magnitude = 10.0 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    start = math.floor(lo / step + 1e-9) * step
    ticks: list[float] = []
    value = start
    while value < hi - 1e-9:
        ticks.append(round(value, 10))
        value += step
    ticks.append(round(value, 10))
    return ticks


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- SVG primitives -------------------------------------------------------


@dataclass
class Svg:
    width: int
    height: int
    parts: list[str] = field(default_factory=list)

    def add(self, element: str) -> None:
        self.parts.append(element)

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        size: int = 11,
        anchor: str = "start",
        colour: str = TEXT,
        weight: str = "normal",
    ) -> None:
        self.add(
            f"<text x='{_num(x)}' y='{_num(y)}' font-size='{size}' text-anchor='{anchor}' "
            f"fill='{colour}' font-weight='{weight}' {FONT}>{escape(content)}</text>"
        )

    def line(
        self, x1: float, y1: float, x2: float, y2: float, colour: str, width: float = 1
    ) -> None:
        self.add(
            f"<line x1='{_num(x1)}' y1='{_num(y1)}' x2='{_num(x2)}' y2='{_num(y2)}' "
            f"stroke='{colour}' stroke-width='{_num(width)}'/>"
        )

    def bar(self, x: float, y: float, w: float, h: float, colour: str) -> None:
        """A bar anchored on its baseline, rounded only at the data end."""
        if h <= 0:
            return
        r = min(4.0, w / 2, h)
        d = (
            f"M{_num(x)},{_num(y + h)} V{_num(y + r)} Q{_num(x)},{_num(y)} {_num(x + r)},{_num(y)} "
            f"H{_num(x + w - r)} Q{_num(x + w)},{_num(y)} {_num(x + w)},{_num(y + r)} "
            f"V{_num(y + h)} Z"
        )
        self.add(f"<path d='{d}' fill='{colour}'/>")

    def polyline(
        self, points: Sequence[tuple[float, float]], colour: str, dashed: bool = False
    ) -> None:
        coords = " ".join(f"{_num(x)},{_num(y)}" for x, y in points)
        dash = " stroke-dasharray='6 4'" if dashed else ""
        self.add(
            f"<polyline points='{coords}' fill='none' stroke='{colour}' stroke-width='2' "
            f"stroke-linejoin='round' stroke-linecap='round'{dash}/>"
        )

    def dot(self, x: float, y: float, colour: str, hollow: bool = False) -> None:
        if hollow:
            self.add(
                f"<circle cx='{_num(x)}' cy='{_num(y)}' r='4' fill='{SURFACE}' "
                f"stroke='{colour}' stroke-width='2'/>"
            )
            return
        self.add(
            f"<circle cx='{_num(x)}' cy='{_num(y)}' r='4' fill='{colour}' "
            f"stroke='{SURFACE}' stroke-width='2'/>"
        )

    def legend(self, x: float, y: float, entries: Sequence[tuple[str, str]]) -> None:
        cursor = x
        for label, colour in entries:
            self.add(
                f"<rect x='{_num(cursor)}' y='{_num(y - 9)}' width='10' height='10' rx='2' "
                f"fill='{colour}'/>"
            )
            self.text(cursor + 14, y, label, colour=TEXT_MUTED)
            cursor += 24 + 6.2 * len(label)

    def render(self, title: str) -> str:
        body = "\n".join(self.parts)
        return (
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.width}' "
            f"height='{self.height}' viewBox='0 0 {self.width} {self.height}' role='img'>\n"
            f"<title>{escape(title)}</title>\n"
            f"<rect width='100%' height='100%' fill='{SURFACE}'/>\n{body}\n</svg>\n"
        )


@dataclass
class Axes:
    """A plotting box with linear scales; y grows upward."""

    svg: Svg
    left: float
    top: float
    width: float
    height: float
    x_range: tuple[float, float]
    y_range: tuple[float, float]
    log_x: bool = False

    def sx(self, value: float) -> float:
        lo, hi = self.x_range
        if self.log_x:
            lo, hi, value = math.log10(lo), math.log10(hi), math.log10(value)
        return self.left + (value - lo) / (hi - lo) * self.width

    def sy(self, value: float) -> float:
        lo, hi = self.y_range
        return self.top + self.height - (value - lo) / (hi - lo) * self.height

    def y_grid(self, ticks: Sequence[float], label: str | None = None) -> None:
        for tick in ticks:
            y = self.sy(tick)
            self.svg.line(self.left, y, self.left + self.width, y, GRID)
            self.svg.text(
                self.left - 6, y + 4, _num(tick), size=10, anchor="end", colour=TEXT_MUTED
            )
        self.svg.line(
            self.left, self.top + self.height, self.left + self.width, self.top + self.height, AXIS
        )
        if label:
            cx, cy = self.left - 38, self.top + self.height / 2
            self.svg.add(
                f"<text transform='translate({_num(cx)},{_num(cy)}) rotate(-90)' font-size='11' "
                f"text-anchor='middle' fill='{TEXT_MUTED}' {FONT}>{escape(label)}</text>"
            )

    def x_ticks(self, ticks: Sequence[float], label: str | None = None) -> None:
        base = self.top + self.height
        for tick in ticks:
            x = self.sx(tick)
            self.svg.line(x, base, x, base + 4, AXIS)
            self.svg.text(x, base + 16, _num(tick), size=10, anchor="middle", colour=TEXT_MUTED)
        if label:
            self.svg.text(
                self.left + self.width / 2, base + 32, label, anchor="middle", colour=TEXT_MUTED
            )


# --- Figures ----------------------------------------------------------------


@dataclass
class Figure:
    name: str
    title: str
    caption: str
    inputs: list[Path]
    svg: str
    rows: list[dict[str, Any]]


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def detector_comparison(benchmarks: Path) -> Figure | None:
    """Event precision and recall for every scored run, one panel per scene."""
    scenes = [
        ("synthetic-geometry", "Geometry stress and control"),
        ("synthetic-reference", "Against OPERA DIST-ALERT-S1"),
        ("synthetic-priors", "Built-in vs fitted priors"),
    ]
    inputs = [benchmarks / name / "reports" / "comparison.json" for name, _ in scenes]
    if not all(path.exists() for path in inputs):
        return None
    panels = [(title, _load(path)["rows"]) for (_, title), path in zip(scenes, inputs, strict=True)]
    rows = [
        {
            "scene": title,
            "benchmark": row["benchmark"],
            "detector": row["detector"],
            "event_precision": row["event_precision"],
            "event_recall": row["event_recall"],
            "synthetic": row.get("synthetic"),
        }
        for title, scene_rows in panels
        for row in scene_rows
    ]
    n_runs = sum(len(r) for _, r in panels)
    width = 120 + 92 * n_runs + 40 * len(panels)
    svg = Svg(width, 345)
    svg.text(16, 22, "Event precision and recall by run", size=14, weight="bold")
    svg.legend(16, 44, [("precision", SERIES[0]), ("recall", SERIES[1])])
    left = 64.0
    for title, scene_rows in panels:
        panel_width = 92 * len(scene_rows)
        axes = Axes(svg, left, 95, panel_width, 170, (0, 1), (0, 1))
        axes.y_grid([0, 0.5, 1], "fraction of events" if left == 64 else None)
        svg.text(left, 74, title, size=11, weight="bold")
        for i, row in enumerate(scene_rows):
            x0 = left + 92 * i + 18
            for j, key in enumerate(("event_precision", "event_recall")):
                value = float(row[key])
                x = x0 + j * 28
                top = axes.sy(value)
                svg.bar(x, top, 26, axes.sy(0) - top, SERIES[j])
                svg.text(x + 13, top - 4, _num(value), size=9, anchor="middle", colour=TEXT_MUTED)
            short = row["benchmark"].split("-", 1)[-1]
            svg.text(x0 + 27, 283, short, size=10, anchor="middle")
            svg.text(
                x0 + 27,
                297,
                row["detector"].split(" ")[0],
                size=9,
                anchor="middle",
                colour=TEXT_MUTED,
            )
        left += panel_width + 40
    svg.text(
        16,
        333,
        "Synthetic scenes: scaffolding for the method, not claims about any forest.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "Event-level precision and recall of each scored run on the synthetic scenes. "
        "Each bar is lifted from that run's report; nothing is recomputed."
    )
    return Figure(
        "detector-comparison",
        "Event precision and recall by run",
        caption,
        inputs,
        svg.render("Event precision and recall by run"),
        rows,
    )


REFERENCE_SETTING = "anomaly_sigma=3"
ONE_PASS_SETTING = "min_cluster_pixels=6, min_persistence_pairs=1"


def injection_detectability(benchmarks: Path) -> Figure | None:
    """Probability of detecting a full-fill blob against its area.

    Columns are the two recovery models; rows are the reference filter setting
    and the one-pass setting, because the contrast between them is the finding:
    a clearing that regrows is invisible under two-pass persistence.
    """
    path = benchmarks / "synthetic-injection" / "reports" / "injection.json"
    if not path.exists():
        return None
    report = _load(path)
    modes = [("persistent", "stays cleared"), ("drop-recover", "regrows to bare ground")]
    settings = [
        (REFERENCE_SETTING, "reference setting"),
        (ONE_PASS_SETTING, "one-pass persistence"),
    ]
    detectors = sorted({c["detector"] for c in report["classes"]})[:2]
    series: dict[tuple[str, str, str], list[tuple[float, float]]] = {}
    for c in report["classes"]:
        if c["shape"] != "blob" or c["fill"] != 1.0 or c["detector"] not in detectors:
            continue
        key = (c["setting"], c["recovery"], c["detector"])
        series.setdefault(key, []).append((float(c["area_ha"]), float(c["p_detect"])))
    if not series:
        return None
    rows = [
        {"setting": st, "recovery": mode, "detector": det, "area_ha": a, "p_detect": p}
        for (st, mode, det), points in sorted(series.items())
        if st in dict(settings) and mode in dict(modes)
        for a, p in sorted(points)
    ]
    areas = [a for points in series.values() for a, _ in points if a > 0]
    x_lo = 10.0 ** math.floor(math.log10(min(areas)))
    x_hi = 10.0 ** math.ceil(math.log10(max(areas)))
    x_ticks = [t for t in (0.1, 0.3, 1, 3, 10, 30, 100, 300) if x_lo <= t <= x_hi]
    svg = Svg(720, 560)
    svg.text(16, 22, "Detection probability of an implanted clearing", size=14, weight="bold")
    svg.legend(16, 44, [(d, SERIES[i]) for i, d in enumerate(detectors)])
    if len(detectors) > 1:
        svg.text(
            260,
            44,
            f"{detectors[1]} dashed with hollow markers, so coinciding lines stay visible",
            size=10,
            colour=TEXT_MUTED,
        )
    for r, (setting, setting_label) in enumerate(settings):
        for k, (mode, mode_label) in enumerate(modes):
            axes = Axes(svg, 80 + k * 330, 95 + r * 225, 260, 150, (x_lo, x_hi), (0, 1), log_x=True)
            axes.y_grid([0, 0.5, 1], "P(detect)" if k == 0 else None)
            axes.x_ticks(x_ticks, "clearing area (ha, log scale)" if r == 1 else None)
            svg.text(
                axes.left, axes.top - 12, f"{mode_label}, {setting_label}", size=11, weight="bold"
            )
            for i, det in enumerate(detectors):
                points = sorted(series.get((setting, mode, det), []))
                xy = [(axes.sx(a), axes.sy(p)) for a, p in points if a > 0]
                if xy:
                    svg.polyline(xy, SERIES[i], dashed=i == 1)
                    for x, y in xy:
                        svg.dot(x, y, SERIES[i], hollow=i == 1)
    svg.text(
        16,
        548,
        f"Full-fill blobs, {report['grid']['replicates']} replicates per size; synthetic stack. "
        f"Settings: {REFERENCE_SETTING}; {ONE_PASS_SETTING}.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "Probability that each detector reports an implanted, fully cleared blob, "
        "against its area, for a clearing that stays bare and one that regrows to "
        "bare-ground coherence, under the reference filters and with one-pass persistence."
    )
    return Figure(
        "injection-detectability",
        "Detection probability of an implanted clearing",
        caption,
        [path],
        svg.render("Detection probability of an implanted clearing"),
        rows,
    )


def threshold_sweep(benchmarks: Path) -> Figure | None:
    """Implant recall per filter setting, with the false-alarm cost written beside it."""
    path = benchmarks / "synthetic-injection" / "reports" / "injection.json"
    if not path.exists():
        return None
    sweep = _load(path)["threshold_sweep"]
    if not sweep:
        return None
    settings: list[str] = []
    for entry in sweep:
        if entry["setting"] not in settings:
            settings.append(entry["setting"])
    detectors: list[str] = []
    for entry in sweep:
        if entry["detector"] not in detectors:
            detectors.append(entry["detector"])
    detectors = detectors[:2]
    lookup = {(e["detector"], e["setting"]): e for e in sweep}
    rows = [
        {
            "detector": e["detector"],
            "setting": e["setting"],
            "implant_recall": e["implant_recall"],
            "background_per_100km2_per_pass": e["background_per_100km2_per_pass"],
        }
        for e in sweep
        if e["detector"] in detectors
    ]
    row_height = 22 * len(detectors) + 14
    height = 100 + row_height * len(settings)
    svg = Svg(760, int(height))
    svg.text(16, 22, "Implant recall and background alarms by setting", size=14, weight="bold")
    svg.legend(16, 44, [(d, SERIES[i]) for i, d in enumerate(detectors)])
    plot_left, plot_width = 290.0, 300.0
    x_hi = max(0.5, max(float(e["implant_recall"]) for e in sweep))
    top = 70.0
    svg.text(
        plot_left + plot_width + 12,
        top - 6,
        "background / 100 km² / pass",
        size=10,
        colour=TEXT_MUTED,
    )
    for s, setting in enumerate(settings):
        y0 = top + s * row_height
        svg.text(plot_left - 10, y0 + row_height / 2 + 2, setting, size=10, anchor="end")
        for i, det in enumerate(detectors):
            entry = lookup.get((det, setting))
            if entry is None:
                continue
            value = float(entry["implant_recall"])
            y = y0 + 4 + i * 22
            length = value / x_hi * plot_width
            svg.add(
                f"<path d='M{_num(plot_left)},{_num(y)} H{_num(plot_left + max(length - 4, 0))} "
                f"Q{_num(plot_left + length)},{_num(y)} {_num(plot_left + length)},{_num(y + 4)} "
                f"V{_num(y + 16)} Q{_num(plot_left + length)},{_num(y + 20)} "
                f"{_num(plot_left + max(length - 4, 0))},{_num(y + 20)} H{_num(plot_left)} Z' "
                f"fill='{SERIES[i]}'/>"
                if length > 4
                else f"<rect x='{_num(plot_left)}' y='{_num(y)}' width='{_num(length)}' "
                f"height='20' fill='{SERIES[i]}'/>"
            )
            svg.text(plot_left + length + 6, y + 14, _num(value), size=10, colour=TEXT_MUTED)
            svg.text(
                plot_left + plot_width + 12,
                y + 14,
                _num(float(entry["background_per_100km2_per_pass"])),
                size=10,
                colour=TEXT_MUTED,
            )
    axis_y = top + row_height * len(settings)
    svg.line(plot_left, top - 2, plot_left, axis_y, AXIS)
    svg.text(plot_left, axis_y + 16, "implant recall (all implants)", size=10, colour=TEXT_MUTED)
    caption = (
        "Share of all implanted clearings each detector finds under each filter setting, with "
        "the rate of detections on the untouched background beside it."
    )
    return Figure(
        "threshold-sweep",
        "Implant recall and background alarms by setting",
        caption,
        [path],
        svg.render("Implant recall and background alarms by setting"),
        rows,
    )


EVIDENCE_POLYGONS = ["gap-clearing", "baseline-clearing", "rain"]


def polygon_evidence(benchmarks: Path) -> Figure | None:
    """Ring contrast and residual z, pair by pair, for labelled polygons."""
    path = benchmarks / "synthetic-geometry" / "reports" / "evidence-stress.json"
    if not path.exists():
        return None
    report = _load(path)
    usable = [p for p in report["polygons"] if any(s["contrast"] is not None for s in p["series"])]
    by_id = {p["id"]: p for p in usable}
    polygons = [by_id[i] for i in EVIDENCE_POLYGONS if i in by_id] or usable
    polygons = polygons[:3]
    if not polygons:
        return None
    rows = [
        {
            "polygon_id": p["id"],
            "status": p["properties"].get("status"),
            "pair": s["pair"],
            "date": s["date"],
            "temporal_baseline_days": s["temporal_baseline_days"],
            "contrast": s["contrast"],
            "z_median": s["z_median"],
        }
        for p in polygons
        for s in p["series"]
    ]
    n_pairs = max(s["pair"] for p in polygons for s in p["series"])
    measures = [
        ("contrast", "ring minus inside coherence"),
        ("z_median", "median residual z (v1-physics)"),
    ]
    svg = Svg(760, 365)
    svg.text(16, 22, "Per-polygon evidence, pair by pair", size=14, weight="bold")
    legend = [
        (f"{p['id']} ({p['properties'].get('status', 'unlabelled')})", SERIES[i])
        for i, p in enumerate(polygons)
    ]
    svg.legend(16, 44, legend)
    for k, (key, label) in enumerate(measures):
        values = [s[key] for p in polygons for s in p["series"] if s[key] is not None]
        ticks = nice_ticks(min(0.0, min(values)), max(values))
        axes = Axes(svg, 70 + k * 350, 95, 290, 190, (0, n_pairs), (ticks[0], ticks[-1]))
        axes.y_grid(ticks)
        axes.x_ticks(nice_ticks(0, n_pairs), "pair index")
        svg.text(axes.left, 80, label, size=11, weight="bold")
        for i, polygon in enumerate(polygons):
            xy = [
                (axes.sx(s["pair"]), axes.sy(s[key]))
                for s in polygon["series"]
                if s[key] is not None
            ]
            if xy:
                svg.polyline(xy, SERIES[i])
            onset = polygon.get("onset_pair")
            if onset is not None:
                ox = axes.sx(onset)
                svg.add(
                    f"<line x1='{_num(ox)}' y1='{_num(axes.top)}' x2='{_num(ox)}' "
                    f"y2='{_num(axes.top + axes.height)}' stroke='{SERIES[i]}' "
                    "stroke-width='1' stroke-dasharray='3 3'/>"
                )
    svg.text(
        16,
        352,
        "Dashed line: onset under the detection rule. Synthetic stack.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each labelled polygon, the coherence contrast with a ring of surrounding forest and "
        "the median v1-physics residual, pair by pair; the dashed line marks onset under the rule. "
        "The residual fades once the rolling baseline absorbs a clearing; "
        "the ring contrast does not."
    )
    return Figure(
        "polygon-evidence",
        "Per-polygon evidence, pair by pair",
        caption,
        [path],
        svg.render("Per-polygon evidence, pair by pair"),
        rows,
    )


REAL_SITES = ["amazon-para", "oregon-coast-range", "eastern-woodland"]
REAL_SITE_TITLES = {
    "amazon-para": "Para, Brazil (tropical)",
    "oregon-coast-range": "Oregon Coast Range (conifer)",
    "eastern-woodland": "Virginia (broadleaf)",
}
REAL_HISTORIES = [
    ("forest-cut-later", "forest, cleared 2022-23"),
    ("cut-during-2020", "cleared during 2020"),
    ("cut-2016-2018", "cleared 2016-18"),
]
REAL_SEASONS = ["winter", "spring", "summer", "fall"]


def real_clearing_coherence(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 12-day coherence by season for forest cleared in different years."""
    folder = benchmarks.parent / "results" / "public-coherence"
    paths = [folder / f"{site}.json" for site in REAL_SITES]
    if not all(p.exists() for p in paths):
        return None
    reports = [_load(p) for p in paths]
    rows = []
    for report in reports:
        history = report["groups"]["loss-history"]
        for key, label in REAL_HISTORIES:
            for season in REAL_SEASONS:
                cell = history[key]["seasons"][season]["coherence"]["12"]
                rows.append(
                    {
                        "site": report["site"],
                        "history": key,
                        "history_label": label,
                        "season": season,
                        "interval_days": 12,
                        "n_cells": cell.get("n", 0),
                        "mean_coherence": cell.get("mean"),
                        "median_coherence": cell.get("median"),
                    }
                )
    top = max(r["mean_coherence"] or 0.0 for r in rows)
    ticks = nice_ticks(0.0, top)
    svg = Svg(780, 340)
    svg.text(
        16, 22, "Real Sentinel-1 data: clearing raises 12-day coherence", size=14, weight="bold"
    )
    svg.legend(16, 44, [(label, SERIES[i]) for i, (_, label) in enumerate(REAL_HISTORIES)])
    for k, report in enumerate(reports):
        axes = Axes(svg, 60 + k * 245, 95, 200, 180, (-0.4, 3.4), (ticks[0], ticks[-1]))
        axes.y_grid(ticks, "mean 12-day coherence" if k == 0 else None)
        base = axes.top + axes.height
        for j, season in enumerate(REAL_SEASONS):
            svg.text(axes.sx(j), base + 16, season, size=10, anchor="middle", colour=TEXT_MUTED)
        svg.text(axes.left, 80, REAL_SITE_TITLES[report["site"]], size=11, weight="bold")
        for i, (key, _) in enumerate(REAL_HISTORIES):
            points = [
                (axes.sx(j), axes.sy(r["mean_coherence"]))
                for j, season in enumerate(REAL_SEASONS)
                for r in rows
                if r["site"] == report["site"]
                and r["history"] == key
                and r["season"] == season
                and r["mean_coherence"] is not None
            ]
            svg.polyline(points, SERIES[i])
            for x, y in points:
                svg.dot(x, y, SERIES[i])
    svg.text(
        16,
        322,
        "Global Seasonal Sentinel-1 Coherence (Dec 2019 - Nov 2020), C-band VV; forest loss year "
        "from Hansen GFC v1.11. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "Mean 12-day Sentinel-1 VV coherence by season for 3-arcsecond cells that were closed "
        "forest in 2000 and were cleared during 2020, cleared in 2022-23 (still forest during "
        "the coherence year: the control), or cleared in 2016-18. Cells cleared during 2020 "
        "become more coherent than the control; the control matches undisturbed forest."
    )
    return Figure(
        "real-clearing-coherence",
        "Real Sentinel-1 data: clearing raises 12-day coherence",
        caption,
        paths,
        svg.render("Real Sentinel-1 data: clearing raises 12-day coherence"),
        rows,
    )


REAL_DETECTION_SEASON = "fall"
REAL_FALSE_ALARM_TARGET = 0.01


def _share_label(bounds: Sequence[float]) -> str:
    lo, hi = bounds
    return f"{round(lo * 100)}-{round(hi * 100)}%"


def real_partial_clearing(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 recall at a fixed false-alarm rate, by how much of a cell was cleared."""
    folder = benchmarks.parent / "results" / "public-coherence"
    paths = [folder / f"{site}.json" for site in REAL_SITES]
    if not all(p.exists() for p in paths):
        return None
    reports = [_load(p) for p in paths]
    rows = []
    for report in reports:
        by_share = report.get("detection", {}).get("by_loss_share", {})
        season = by_share.get(REAL_DETECTION_SEASON, {})
        points = [
            p
            for p in season.get("operating_points", [])
            if p["target_false_alarm_rate"] == REAL_FALSE_ALARM_TARGET
        ]
        if not points:
            return None
        point = points[0]
        for j, row in enumerate(point["bins"]):
            rows.append(
                {
                    "site": report["site"],
                    "season": REAL_DETECTION_SEASON,
                    "bin": j,
                    "loss_share": _share_label(row["loss_share"]),
                    "n_cells": row["n"],
                    "median_cleared_ha": row.get("median_cleared_ha"),
                    "threshold": point["threshold"],
                    "false_alarm_rate": point["false_alarm_rate"],
                    "recall": row.get("recall"),
                }
            )
    labels = sorted({(r["bin"], r["loss_share"]) for r in rows})
    title = "Real Sentinel-1 data: partly cleared cells are mostly missed"
    svg = Svg(780, 360)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 44, [(REAL_SITE_TITLES[r["site"]], SERIES[k]) for k, r in enumerate(reports)])
    axes = Axes(svg, 80, 70, 660, 210, (-0.4, len(labels) - 0.6), (0.0, 1.0))
    axes.y_grid([0.0, 0.25, 0.5, 0.75, 1.0], "share of cleared cells found")
    base = axes.top + axes.height
    for j, label in labels:
        svg.text(axes.sx(j), base + 16, label, size=10, anchor="middle", colour=TEXT_MUTED)
    svg.text(
        axes.left + axes.width / 2,
        base + 34,
        "share of the cell cleared during 2020",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for k, report in enumerate(reports):
        points = [
            (axes.sx(r["bin"]), axes.sy(r["recall"]))
            for r in rows
            if r["site"] == report["site"] and r["recall"] is not None
        ]
        svg.polyline(points, SERIES[k])
        for x, y in points:
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        344,
        "12-day Sentinel-1 VV coherence, Sep - Nov 2020; threshold flags at most 1% of stable "
        "forest at each site. Forest loss from Hansen GFC v1.11. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "Share of closed-forest 3-arcsecond cells found, by how much of the cell Hansen GFC "
        "records as lost in 2020, when the 12-day coherence threshold is set so that at most 1% "
        "of stable-forest cells are flagged. Mostly cleared cells are found; cells less than "
        "half cleared are found at a few times the false-alarm rate."
    )
    return Figure("real-partial-clearing", title, caption, paths, svg.render(title), rows)


SITE_SHORT_TITLES = {
    "amazon-para": "Para, Brazil",
    "oregon-coast-range": "Oregon Coast Range",
    "eastern-woodland": "Virginia",
    "sumatra-riau": "Riau, Sumatra",
    "central-kalimantan": "Central Kalimantan",
    "congo-basin": "Congo basin",
    "bolivia-chiquitania": "Chiquitania, Bolivia",
    "alberta-boreal": "Alberta, boreal",
    "sweden-boreal": "Sweden, boreal",
    "georgia-pine": "Georgia, pine",
    "honduras-moskitia": "Mosquitia, Honduras",
    "guatemala-peten": "Peten, Guatemala",
}
THRESHOLD_CHOICES = (
    ("plain", "threshold set 50 km away"),
    ("self", "threshold set on the watched forest"),
)


def real_threshold_choice(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 false alarms and recall for a borrowed and a self-set threshold."""
    path = benchmarks.parent / "results" / "public-coherence" / "matched-calibration.json"
    if not path.exists():
        return None
    report = _load(path)
    directions = ("east-sets-west", "west-sets-east")
    rows = []
    for site in report["sites"]:
        if any("status" in site.get(d, {"status": "missing"}) for d in directions):
            continue
        row: dict[str, Any] = {"site": site["site"]}
        for key, _ in THRESHOLD_CHOICES:
            row[f"{key}_false_alarm_worst"] = max(
                site[d][f"{key} year-end false_alarm"] for d in directions
            )
            row[f"{key}_recall_mean"] = round(
                sum(site[d][f"{key} year-end recall"] for d in directions) / 2, 4
            )
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r["plain_false_alarm_worst"])
    title = "Real Sentinel-1 data: a borrowed threshold overshoots, a self-set one finds less"
    row_h = 22
    top = 76
    height = top + row_h * len(rows) + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, [(label, SERIES[k]) for k, (_, label) in enumerate(THRESHOLD_CHOICES)])
    plot_h = row_h * len(rows)
    fa_max = max(0.02, max(r["plain_false_alarm_worst"] for r in rows) * 1.1)
    fa = Axes(svg, 170, top, 270, plot_h, (0.0, fa_max), (0.0, 1.0))
    rc = Axes(svg, 490, top, 270, plot_h, (0.0, 1.0), (0.0, 1.0))
    fa_ticks = [t for t in nice_ticks(0.0, fa_max) if t <= fa_max]
    for axes, ticks, label in (
        (fa, fa_ticks, "false alarms, worse direction"),
        (rc, [0.0, 0.25, 0.5, 0.75, 1.0], "2020 clearings found, mean of directions"),
    ):
        for tick in ticks:
            x = axes.sx(tick)
            svg.line(x, top, x, top + plot_h, GRID)
        svg.line(axes.left, top + plot_h, axes.left + axes.width, top + plot_h, AXIS)
        for tick in ticks:
            svg.text(
                axes.sx(tick),
                top + plot_h + 16,
                f"{round(tick * 100, 1):g}%",
                size=10,
                anchor="middle",
                colour=TEXT_MUTED,
            )
        svg.text(
            axes.left + axes.width / 2,
            top + plot_h + 34,
            label,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    target = fa.sx(REAL_FALSE_ALARM_TARGET)
    svg.add(
        f"<line x1='{_num(target)}' y1='{_num(top - 6)}' x2='{_num(target)}' "
        f"y2='{_num(top + plot_h)}' stroke='{TEXT_MUTED}' stroke-width='1' "
        "stroke-dasharray='4 3'/>"
    )
    svg.text(target, top - 10, "1% target", size=10, anchor="middle", colour=TEXT_MUTED)
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            162, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        for axes, field_name in ((fa, "false_alarm_worst"), (rc, "recall_mean")):
            xs = [axes.sx(row[f"{key}_{field_name}"]) for key, _ in THRESHOLD_CHOICES]
            svg.line(min(xs), y, max(xs), y, AXIS, 2)
            for k, x in enumerate(xs):
                svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "12-day Sentinel-1 VV coherence, Sep - Nov 2020; east and west halves of each tile, "
        "1,000 stable cells, 50 draws. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the threshold is set either from 1,000 stable-forest cells in the other "
        "half of the tile or from 1,000 cells of the watched half's own forest, with no labels "
        "for 2020, aiming at 1% false alarms. Left: false alarms on stable forest in the worse "
        "of the two directions. Right: share of 2020 clearings found, averaged over both."
    )
    return Figure("real-threshold-choice", title, caption, [path], svg.render(title), rows)


TWO_SIGNAL_PANELS = (
    ("two-signal-watch.json", "coherence watch", "both watch", "With labelled stable forest"),
    (
        "two-signal-sequential.json",
        "coherence cleaned-watch",
        "both cleaned-watch",
        "With no labels for 2020",
    ),
)


def real_two_signal(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 recall of a coherence watch and a coherence + VH-drop watch."""
    root = benchmarks.parent / "results" / "public-coherence"
    paths = [root / name for name, *_ in TWO_SIGNAL_PANELS]
    if not all(p.exists() for p in paths):
        return None
    by_site: dict[str, dict[str, Any]] = {}
    for (_, one, both, _), path in zip(TWO_SIGNAL_PANELS, paths, strict=True):
        for site in _load(path)["sites"]:
            if "status" in site:
                continue
            row = by_site.setdefault(site["site"], {"site": site["site"]})
            for key in (one, both):
                value = site[key]
                row[key] = value["recall"] if isinstance(value, dict) else value
    keys = [k for _, one, both, _ in TWO_SIGNAL_PANELS for k in (one, both)]
    rows = [r for r in by_site.values() if all(k in r for k in keys)]
    if not rows:
        return None
    rows.sort(key=lambda r: r["coherence watch"] - r["both watch"])
    title = "Real Sentinel-1 data: watching backscatter beside coherence finds more"
    row_h = 22
    top = 92
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, [("VV coherence", SERIES[0]), ("VV coherence + VH drop", SERIES[1])])
    panels = [
        Axes(svg, 170, top, 270, plot_h, (0.0, 1.0), (0.0, 1.0)),
        Axes(svg, 490, top, 270, plot_h, (0.0, 1.0), (0.0, 1.0)),
    ]
    ticks = [0.0, 0.25, 0.5, 0.75, 1.0]
    for axes, (_, _, _, heading) in zip(panels, TWO_SIGNAL_PANELS, strict=True):
        svg.text(axes.left + axes.width / 2, top - 12, heading, anchor="middle")
        for tick in ticks:
            x = axes.sx(tick)
            svg.line(x, top, x, top + plot_h, GRID)
            svg.text(
                x,
                top + plot_h + 16,
                f"{round(tick * 100):d}%",
                size=10,
                anchor="middle",
                colour=TEXT_MUTED,
            )
        svg.line(axes.left, top + plot_h, axes.left + axes.width, top + plot_h, AXIS)
        svg.text(
            axes.left + axes.width / 2,
            top + plot_h + 34,
            "2020 clearings found at 1% false alarms",
            anchor="middle",
            colour=TEXT_MUTED,
        )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            162, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        for axes, (_, one, both, _) in zip(panels, TWO_SIGNAL_PANELS, strict=True):
            xs = [axes.sx(row[one]), axes.sx(row[both])]
            svg.line(min(xs), y, max(xs), y, AXIS, 2)
            for k, x in enumerate(xs):
                svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "12-day Sentinel-1 VV coherence and VH backscatter drop since Dec - Feb, "
        "Mar - Nov 2020 season watch. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the share of 2020 clearings found at 1% false alarms by a season watch "
        "on VV coherence alone and on VV coherence with the VH backscatter drop. Left: "
        "thresholds set on labelled stable forest. Right: thresholds set on the watched forest "
        "itself, season by season, dropping cells already flagged."
    )
    return Figure("real-two-signal", title, caption, paths, svg.render(title), rows)


PERSISTENCE_ORDER = (
    "honduras-moskitia",
    "congo-basin",
    "sumatra-riau",
    "central-kalimantan",
    "amazon-para",
    "bolivia-chiquitania",
    "guatemala-peten",
    "eastern-woodland",
    "oregon-coast-range",
    "alberta-boreal",
    "sweden-boreal",
    "georgia-pine",
)


def real_clearing_persistence(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 share of each year's clearings that still looks open in 2020."""
    path = benchmarks.parent / "results" / "public-coherence" / "clearing-persistence.json"
    if not path.exists():
        return None
    sites = {s["site"]: s for s in _load(path)["sites"] if "winter" in s}
    sites = {k: v for k, v in sites.items() if "by year [cells, open share]" in v["winter"]}
    order = [s for s in PERSISTENCE_ORDER if s in sites] + sorted(
        s for s in sites if s not in PERSISTENCE_ORDER
    )
    if not order:
        return None
    rows: list[dict[str, Any]] = []
    cols, pw, ph, gap_x, gap_y = 4, 160, 96, 30, 62
    left, top = 56, 96
    n_rows = math.ceil(len(order) / cols)
    width = left + cols * pw + (cols - 1) * gap_x + 20
    height = top + n_rows * (ph + gap_y) + 30
    title = "Real Sentinel-1 data: how long a clearing still looks open"
    svg = Svg(width, height)
    svg.text(16, 22, title, size=14, weight="bold")
    for k, line in enumerate(
        (
            "Share of each year's clearings that looks open in Dec 2019 - Feb 2020 (line).",
            "Hollow dots: forest cut in 2021-2023, still standing then. Dashed: stable forest.",
        )
    ):
        svg.text(16, 42 + 14 * k, line, size=10, colour=TEXT_MUTED)
    for i, name in enumerate(order):
        winter = sites[name]["winter"]
        r, c = divmod(i, cols)
        axes = Axes(
            svg,
            left + c * (pw + gap_x),
            top + r * (ph + gap_y),
            pw,
            ph,
            (2000.5, 2023.5),
            (0.0, 1.0),
        )
        svg.text(axes.left, axes.top - 10, SITE_SHORT_TITLES.get(name, name), weight="bold")
        for tick in (0.0, 0.5, 1.0):
            y = axes.sy(tick)
            svg.line(axes.left, y, axes.left + pw, y, GRID)
            if c == 0:
                svg.text(
                    axes.left - 6,
                    y + 4,
                    f"{round(tick * 100)}%",
                    size=10,
                    anchor="end",
                    colour=TEXT_MUTED,
                )
        svg.line(axes.left, axes.top + ph, axes.left + pw, axes.top + ph, AXIS)
        for tick in (2001, 2010, 2019):
            svg.text(
                axes.sx(tick),
                axes.top + ph + 15,
                str(tick),
                size=10,
                anchor="middle",
                colour=TEXT_MUTED,
            )
        chance = float(winter["chance, stable forest"])
        svg.polyline(
            [(axes.left, axes.sy(chance)), (axes.left + pw, axes.sy(chance))], AXIS, dashed=True
        )
        by_year = {int(y): v for y, v in winter["by year [cells, open share]"].items()}
        cleared = [(y, by_year[y]) for y in sorted(by_year) if y <= 2019]
        if cleared:
            svg.polyline([(axes.sx(y), axes.sy(v[1])) for y, v in cleared], SERIES[0])
        for y in sorted(by_year):
            if y >= 2021:
                svg.dot(axes.sx(y), axes.sy(by_year[y][1]), SERIES[0], hollow=True)
        for y in sorted(by_year):
            if y == 2020:
                continue
            rows.append(
                {
                    "site": name,
                    "loss_year": y,
                    "cells": by_year[y][0],
                    "open_share": by_year[y][1],
                    "stable_forest_open_share": chance,
                }
            )
    svg.text(
        16,
        height - 12,
        "Open: 12-day VV coherence higher, or VH backscatter darker, than 99% of stable forest. "
        "Hansen year of loss. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site and each Hansen year of loss, the share of cells cleared that year and "
        "no other that looks open to Sentinel-1 in December 2019 - February 2020: 12-day VV "
        "coherence higher, or VH backscatter darker, than 99% of stable forest. Hollow dots are "
        "forest cut in 2021-2023, still standing then; the dashed line is stable forest."
    )
    return Figure("real-clearing-persistence", title, caption, [path], svg.render(title), rows)


ALERT_VARIANTS = (
    ("all alerts", "No mask"),
    ("dropping cells open in winter", "Drop cells open in Dec - Feb"),
    ("inside a 2019 forest mask", "Forest mask"),
)


def real_alert_share(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 share of a whole site's alerts that land on 2020 loss."""
    path = benchmarks.parent / "results" / "public-coherence" / "alert-anatomy.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        if not all(v in site for v, _ in ALERT_VARIANTS):
            continue
        row: dict[str, Any] = {"site": site["site"]}
        for key, _ in ALERT_VARIANTS:
            row[key] = site[key]["share of alerts on 2020 loss"]
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r["inside a 2019 forest mask"])
    title = "Real Sentinel-1 data: how many of a site's alerts are 2020 loss"
    row_h, top, left, plot_w = 22, 92, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, [(label, SERIES[k]) for k, (_, label) in enumerate(ALERT_VARIANTS)])
    axes = Axes(svg, left, top, plot_w, plot_h, (0.0, 1.0), (0.0, 1.0))
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, GRID)
        svg.text(
            x,
            top + plot_h + 16,
            f"{round(tick * 100):d}%",
            size=10,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Share of alerts on cells with 2020 loss",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [axes.sx(row[key]) for key, _ in ALERT_VARIANTS]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "Two-signal season watch, threshold for 1% false alarms on stable forest, applied to "
        "every cell. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the share of the two-signal watch's alerts that fall on cells with 2020 "
        "loss when the threshold set for 1% false alarms on stable forest is applied to every "
        "cell: with no mask, dropping cells that already looked open in December - February, "
        "and inside a forest mask of cells at least 70% tree cover in 2000 with little loss "
        "since."
    )
    return Figure("real-alert-share", title, caption, [path], svg.render(title), rows)


PATCH_SIZES = ("4", "8")


def real_patch_filter(benchmarks: Path) -> Figure | None:
    """Real Sentinel-1 change in clearings found when small groups of alerts are dropped."""
    path = benchmarks.parent / "results" / "public-coherence" / "patch-filter.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        matched = site.get("same false-alarm rate")
        if not matched or not all(k in matched for k in ("1", *PATCH_SIZES)):
            continue
        base = matched["1"]["2020 clearings found"]
        row: dict[str, Any] = {"site": site["site"], "found, no minimum": base}
        for k in PATCH_SIZES:
            row[f"change, {k} cells"] = round(matched[k]["2020 clearings found"] - base, 4)
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r[f"change, {PATCH_SIZES[-1]} cells"])
    title = "Real Sentinel-1 data: what a minimum patch size does at 1% false alarms"
    row_h, top, left, plot_w = 22, 92, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    lo, hi = -0.15, 0.15
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(
        16,
        46,
        [
            (f"Keep groups of {k}+ cells (about {round(int(k) * 0.8)} ha)", SERIES[i])
            for i, k in enumerate(PATCH_SIZES)
        ],
    )
    axes = Axes(svg, left, top, plot_w, plot_h, (lo, hi), (0.0, 1.0))
    for tick in (-0.15, -0.1, -0.05, 0.0, 0.05, 0.1, 0.15):
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, AXIS if tick == 0 else GRID)
        svg.text(
            x,
            top + plot_h + 16,
            f"{round(tick * 100):+d}" if tick else "0",
            size=10,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Change in 2020 clearings found, percentage points, against no minimum",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [axes.sx(row[f"change, {k} cells"]) for k in PATCH_SIZES]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "Two-signal season watch; threshold lowered until the grouped map flags 1% of stable "
        "forest. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, how many more or fewer 2020 clearings the two-signal watch finds when "
        "alerts are kept only in groups of at least 4 or 8 touching cells and the threshold "
        "is lowered until the grouped map again flags 1% of stable forest."
    )
    return Figure("real-patch-filter", title, caption, [path], svg.render(title), rows)


CELL_SIZES = ("56 m", "83 m", "111 m")


def real_cell_size(benchmarks: Path) -> Figure | None:
    """Share of each site's 2020 loss that sits in cells at least half lost, by cell size."""
    path = benchmarks.parent / "results" / "public-coherence" / "cell-size.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        sizes = site.get("by cell size", {})
        if not all(k in sizes for k in CELL_SIZES):
            continue
        row: dict[str, Any] = {"site": site["site"]}
        for k in CELL_SIZES:
            row[k] = sizes[k]["at least half lost"]
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r[CELL_SIZES[1]])
    title = "Real loss map: how much of 2020's loss fills the cell, by cell size"
    row_h, top, left, plot_w = 22, 92, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, [(f"{k} cells", SERIES[i]) for i, k in enumerate(CELL_SIZES)])
    axes = Axes(svg, left, top, plot_w, plot_h, (0.0, 1.0), (0.0, 1.0))
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, GRID)
        svg.text(
            x,
            top + plot_h + 16,
            f"{round(tick * 100):d}%",
            size=10,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Share of the site's 2020 loss area in cells at least half lost",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [axes.sx(row[k]) for k in CELL_SIZES]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "Hansen 2020 loss at ~30 m grouped into square cells; sizes at the equator. The radar "
        "grid (~93 m) sits between 83 and 111 m.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the share of its 2020 forest loss area that lies in cells at least half "
        "lost in 2020, when the ~30 m loss map is grouped into cells of about 56, 83 and 111 m."
    )
    return Figure("real-cell-size", title, caption, [path], svg.render(title), rows)


OPERATING_RATES = (0.01, 0.001)


def real_operating_points(benchmarks: Path) -> Figure | None:
    """Recall of the two-signal watch at 1 % and 0.1 % false alarms, by site."""
    path = benchmarks.parent / "results" / "public-coherence" / "operating-points.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        by_rate = {p["false alarm rate"]: p for p in site.get("points", [])}
        if not all(r in by_rate for r in OPERATING_RATES):
            continue
        loose, strict = (by_rate[r] for r in OPERATING_RATES)
        rows.append(
            {
                "site": site["site"],
                "recall at 1 %": loose["recall"],
                "recall at 0.1 %": strict["recall"],
                "alerts on clearing at 1 %": loose["share of alerts on 2020 clearing"],
                "alerts on clearing at 0.1 %": strict["share of alerts on 2020 clearing"],
            }
        )
    if not rows:
        return None
    rows.sort(key=lambda r: -r["recall at 0.1 %"] / max(r["recall at 1 %"], 1e-9))
    title = "Real C-band: what the watch keeps when false alarms must be ten times rarer"
    row_h, top, left, plot_w = 22, 92, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, [("1 % false alarms", SERIES[0]), ("0.1 % false alarms", SERIES[1])])
    axes = Axes(svg, left, top, plot_w, plot_h, (0.0, 1.0), (0.0, 1.0))
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, GRID)
        svg.text(
            x,
            top + plot_h + 16,
            f"{round(tick * 100):d}%",
            size=10,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Share of 2020 clearings found by the two-signal watch",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [axes.sx(row["recall at 1 %"]), axes.sx(row["recall at 0.1 %"])]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "Thresholds set on each site's stable forest; sites ordered by the share of recall kept "
        "at 0.1 %.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the share of 2020 clearings the two-signal watch finds when its threshold "
        "flags 1 % and 0.1 % of stable forest, ordered by how much of the recall survives."
    )
    return Figure("real-operating-points", title, caption, [path], svg.render(title), rows)


LABEL_DESIGNS = ("clean labels", "standing last year", "standing last year, trimmed")
LABEL_DESIGN_NAMES = (
    "Stable forest known after the fact",
    "Forest standing last year",
    "Last year's forest, rate raised by 2019's clearing",
)
LABEL_CELLS = 16000
LABEL_RATE = 0.001


def real_label_timing(benchmarks: Path) -> Figure | None:
    """Recall at 0.1 % false alarms, by which labels set the threshold."""
    path = benchmarks.parent / "results" / "public-coherence" / "standing-labels.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        trial = next(
            (
                t
                for t in site.get("trials", [])
                if t["labelled cells"] == LABEL_CELLS and t["false alarm rate"] == LABEL_RATE
            ),
            None,
        )
        if trial is None or not all(d in trial for d in LABEL_DESIGNS):
            continue
        row: dict[str, Any] = {"site": site["site"]}
        for design in LABEL_DESIGNS:
            row[f"recall, {design}"] = trial[design]["mean recall"]
            row[f"false alarms, {design}"] = trial[design]["median false alarms"]
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r["recall, clean labels"])
    title = "Real C-band: a strict threshold needs labels checked for the year being watched"
    row_h, top, left, plot_w = 22, 108, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, list(zip(LABEL_DESIGN_NAMES[:2], SERIES[:2], strict=True)))
    svg.legend(16, 66, [(LABEL_DESIGN_NAMES[2], SERIES[2])])
    axes = Axes(svg, left, top, plot_w, plot_h, (0.0, 1.0), (0.0, 1.0))
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, GRID)
        svg.text(
            x,
            top + plot_h + 16,
            f"{round(tick * 100):d}%",
            size=10,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Share of 2020 clearings found at a 0.1 % false-alarm target",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [axes.sx(row[f"recall, {d}"]) for d in LABEL_DESIGNS]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "16,000 labelled cells, 50 draws; the raised rate gives 3-30 times the target's false "
        "alarms.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the share of 2020 clearings the two-signal watch finds at a 0.1 % "
        "target when its threshold is set on stable forest known after the fact, on forest "
        "standing at the end of 2019, or on that forest with the rate raised by 2019's clearing."
    )
    return Figure("real-label-timing", title, caption, [path], svg.render(title), rows)


AUDIT_DESIGNS = ("unchecked", "top 64x checked", "clean labels")
AUDIT_DESIGN_NAMES = (
    "Last year's forest, unchecked",
    "Top 1,024 checked for this year",
    "Every label clean",
)


def real_label_audit(benchmarks: Path) -> Figure | None:
    """Recall at 0.1 % with unchecked, top-checked and clean labels, by site."""
    path = benchmarks.parent / "results" / "public-coherence" / "label-audit.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        trial = next(
            (t for t in site.get("trials", []) if t["false alarm rate"] == LABEL_RATE), None
        )
        if trial is None or not all(trial.get(d) for d in AUDIT_DESIGNS):
            continue
        row: dict[str, Any] = {"site": site["site"]}
        for design in AUDIT_DESIGNS:
            row[f"recall, {design}"] = trial[design]["mean recall"]
            row[f"false alarms, {design}"] = trial[design]["median false alarms"]
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r["recall, clean labels"])
    title = "Real C-band: checking the top 1,024 of 16,000 labels restores most of a 0.1 % rate"
    row_h, top, left, plot_w = 22, 92, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, list(zip(AUDIT_DESIGN_NAMES, SERIES, strict=True)))
    axes = Axes(svg, left, top, plot_w, plot_h, (0.0, 1.0), (0.0, 1.0))
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, GRID)
        svg.text(
            x,
            top + plot_h + 16,
            f"{round(tick * 100):d}%",
            size=10,
            anchor="middle",
            colour=TEXT_MUTED,
        )
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Share of 2020 clearings found at a 0.1 % false-alarm target",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [axes.sx(row[f"recall, {d}"]) for d in AUDIT_DESIGNS]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "16,000 labels from forest standing at the end of 2019, 30 draws; checks simulated with "
        "the Hansen loss map.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, the share of 2020 clearings the two-signal watch finds at a 0.1 % target "
        "when its threshold is set on last year's forest unchecked, on that forest with visibly "
        "cleared cells dropped from the top 1,024 by score, and on clean labels."
    )
    return Figure("real-label-audit", title, caption, [path], svg.render(title), rows)


CLOUD_DESIGNS = ("half hidden, dropped", "half hidden, dropped and corrected", "clean labels")
CLOUD_DESIGN_NAMES = ("half hidden by cloud, dropped", "dropped and corrected", "clean labels")
CLOUD_TICKS = (0.5, 1.0, 2.0, 4.0)


def real_cloud_correction(benchmarks: Path) -> Figure | None:
    """False alarms at 0.1 % with cloud-hidden labels dropped, corrected or not, by site."""
    path = benchmarks.parent / "results" / "public-coherence" / "cloud-correction.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        trial = next(
            (t for t in site.get("trials", []) if t["false alarm rate"] == LABEL_RATE), None
        )
        if trial is None or not all(trial.get(d) for d in CLOUD_DESIGNS):
            continue
        row: dict[str, Any] = {"site": site["site"]}
        for design in CLOUD_DESIGNS:
            row[f"false alarms / target, {design}"] = round(
                trial[design]["median false alarms"] / LABEL_RATE, 3
            )
            row[f"recall, {design}"] = trial[design]["mean recall"]
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r[f"false alarms / target, {CLOUD_DESIGNS[0]}"])
    title = "Real C-band: scaling the rate for cloud-hidden labels removes the overshoot"
    row_h, top, left, plot_w = 22, 92, 170, 560
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, list(zip(CLOUD_DESIGN_NAMES, SERIES, strict=True)))
    low, high = math.log2(CLOUD_TICKS[0]), math.log2(CLOUD_TICKS[-1])
    axes = Axes(svg, left, top, plot_w, plot_h, (low, high), (0.0, 1.0))

    def sx(multiple: float) -> float:
        return axes.sx(min(max(math.log2(max(multiple, 1e-9)), low), high))

    for tick in CLOUD_TICKS:
        x = sx(tick)
        svg.line(x, top, x, top + plot_h, AXIS if tick == 1.0 else GRID, 2 if tick == 1.0 else 1)
        svg.text(x, top + plot_h + 16, f"{tick:g}×", size=10, anchor="middle", colour=TEXT_MUTED)
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Median false alarms as a multiple of a 0.1 % target (log scale)",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * (i + 0.5)
        svg.text(
            left - 8, y + 4, SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])), anchor="end"
        )
        xs = [sx(row[f"false alarms / target, {d}"]) for d in CLOUD_DESIGNS]
        svg.line(min(xs), y, max(xs), y, AXIS, 2)
        for k, x in enumerate(xs):
            svg.dot(x, y, SERIES[k])
    svg.text(
        16,
        height - 12,
        "16,000 labels from forest standing at the end of 2019, top 1,024 checked, 30 draws; "
        "checks and cloud simulated.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, median false alarms at a 0.1 % target, as a multiple of the target, when "
        "the checked labels hidden by cloud are dropped, when they are dropped and the rate is "
        "scaled by the share of checked cells that could be seen, and with clean labels."
    )
    return Figure("real-cloud-correction", title, caption, [path], svg.render(title), rows)


LAG_PARTS = (
    ("fall alerts on 2021 loss", ("cut next year, first flagged in the fall",)),
    (
        "other later loss",
        ("cut next year, first flagged earlier", "cut two or three years on", "partly lost later"),
    ),
    ("no loss through 2023", ("no loss through 2023",)),
)
LAG_TICKS = (0.0, 0.5, 1.0, 1.5)


def real_dating_lag(benchmarks: Path) -> Figure | None:
    """Year-end false alarms at 0.1 %, split by what Hansen records on the cell later."""
    path = benchmarks.parent / "results" / "public-coherence" / "dating-lag.json"
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    for site in _load(path)["sites"]:
        rate = next((r for r in site.get("rates", []) if r["false alarm rate"] == LABEL_RATE), None)
        if rate is None or "share of false alarms" not in rate:
            continue
        total = rate["false alarms, times the target"]
        shares = rate["share of false alarms"]
        row: dict[str, Any] = {"site": site["site"], "false alarms / target": total}
        for name, keys in LAG_PARTS:
            row[name] = round(total * sum(shares[k] for k in keys), 3)
        row["with the lag rule"] = rate["with the lag rule, times the target"]
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda r: -r["false alarms / target"])
    title = "Real C-band: few false alarms are clearings dated a year late"
    row_h, top, left, plot_w = 22, 92, 170, 520
    plot_h = row_h * len(rows)
    height = top + plot_h + 84
    svg = Svg(780, height)
    svg.text(16, 22, title, size=14, weight="bold")
    svg.legend(16, 46, [(name, SERIES[k]) for k, (name, _) in enumerate(LAG_PARTS)])
    axes = Axes(svg, left, top, plot_w, plot_h, (LAG_TICKS[0], 1.75), (0.0, 1.0))
    for tick in LAG_TICKS:
        x = axes.sx(tick)
        svg.line(x, top, x, top + plot_h, GRID)
        svg.text(x, top + plot_h + 16, f"{tick:g}×", size=10, anchor="middle", colour=TEXT_MUTED)
    svg.line(left, top + plot_h, left + plot_w, top + plot_h, AXIS)
    svg.text(
        left + plot_w / 2,
        top + plot_h + 34,
        "Year-end false alarms as a multiple of a 0.1 % target",
        anchor="middle",
        colour=TEXT_MUTED,
    )
    for i, row in enumerate(rows):
        y = top + row_h * i + 5
        svg.text(
            left - 8,
            y + 10,
            SITE_SHORT_TITLES.get(str(row["site"]), str(row["site"])),
            anchor="end",
        )
        start = 0.0
        for k, (name, _) in enumerate(LAG_PARTS):
            x0, x1 = axes.sx(start), axes.sx(start + row[name])
            if x1 - x0 > 2:
                svg.add(
                    f"<rect x='{_num(x0)}' y='{_num(y)}' width='{_num(x1 - x0 - 2)}' "
                    f"height='{_num(row_h - 10)}' fill='{SERIES[k]}'/>"
                )
            start += row[name]
        svg.text(
            axes.sx(start) + 6,
            y + 10,
            f"{row['false alarms / target']:.2f}×",
            size=10,
            colour=TEXT_MUTED,
        )
    x1 = axes.sx(1.0)
    svg.line(x1, top, x1, top + plot_h, AXIS, 2)
    svg.text(
        16,
        height - 12,
        "Two-signal watch, threshold for 0.1% false alarms on forest never lost; scored against "
        "forest standing at the end of 2020. Real data.",
        size=10,
        colour=TEXT_MUTED,
    )
    caption = (
        "For each site, false alarms at a 0.1 % target when the 2020 watch is scored against "
        "forest still standing at the end of 2020, as a multiple of the target, split by what "
        "Hansen records on the cell later: cut in 2021 and first flagged in September - November, "
        "other later loss, and no loss through 2023. Counting the first part as hits is the lag "
        "rule."
    )
    return Figure("real-dating-lag", title, caption, [path], svg.render(title), rows)


FIGURES: list[Callable[[Path], Figure | None]] = [
    detector_comparison,
    injection_detectability,
    threshold_sweep,
    polygon_evidence,
    real_clearing_coherence,
    real_partial_clearing,
    real_threshold_choice,
    real_two_signal,
    real_clearing_persistence,
    real_alert_share,
    real_patch_filter,
    real_cell_size,
    real_operating_points,
    real_label_timing,
    real_label_audit,
    real_cloud_correction,
    real_dating_lag,
]
FIGURE_NAMES = [
    "detector-comparison",
    "injection-detectability",
    "threshold-sweep",
    "polygon-evidence",
    "real-clearing-coherence",
    "real-partial-clearing",
    "real-threshold-choice",
    "real-two-signal",
    "real-clearing-persistence",
    "real-alert-share",
    "real-patch-filter",
    "real-cell-size",
    "real-operating-points",
    "real-label-timing",
    "real-label-audit",
    "real-cloud-correction",
    "real-dating-lag",
]


def _csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def build_figures(benchmarks: Path, out: Path) -> dict[str, Any]:
    """Write every figure whose reports exist; return the manifest."""
    out.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    for name, builder in zip(FIGURE_NAMES, FIGURES, strict=True):
        figure = builder(benchmarks)
        if figure is None:
            entries.append({"name": name, "status": "missing"})
            continue
        (out / f"{figure.name}.svg").write_text(figure.svg)
        (out / f"{figure.name}.csv").write_text(_csv(figure.rows))
        entries.append(
            {
                "name": figure.name,
                "status": "drawn",
                "title": figure.title,
                "caption": figure.caption,
                "svg": f"{figure.name}.svg",
                "data": f"{figure.name}.csv",
                "inputs": [
                    {
                        "path": p.relative_to(benchmarks.parent).as_posix()
                        if p.is_relative_to(benchmarks.parent)
                        else p.as_posix(),
                        "sha256": sha256_file(p),
                    }
                    for p in figure.inputs
                ],
            }
        )
    manifest = {"figures": entries}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


# --- Croissant ---------------------------------------------------------------

CROISSANT_CONTEXT: dict[str, Any] = {
    "@language": "en",
    "@vocab": "https://schema.org/",
    "citeAs": "cr:citeAs",
    "column": "cr:column",
    "conformsTo": "dct:conformsTo",
    "cr": "http://mlcommons.org/croissant/",
    "rai": "http://mlcommons.org/croissant/RAI/",
    "data": {"@id": "cr:data", "@type": "@json"},
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "dct": "http://purl.org/dc/terms/",
    "examples": {"@id": "cr:examples", "@type": "@json"},
    "extract": "cr:extract",
    "field": "cr:field",
    "fileProperty": "cr:fileProperty",
    "fileObject": "cr:fileObject",
    "fileSet": "cr:fileSet",
    "format": "cr:format",
    "includes": "cr:includes",
    "isLiveDataset": "cr:isLiveDataset",
    "jsonPath": "cr:jsonPath",
    "key": "cr:key",
    "md5": "cr:md5",
    "parentField": "cr:parentField",
    "path": "cr:path",
    "recordSet": "cr:recordSet",
    "references": "cr:references",
    "regex": "cr:regex",
    "repeated": "cr:repeated",
    "replace": "cr:replace",
    "sc": "https://schema.org/",
    "separator": "cr:separator",
    "source": "cr:source",
    "subField": "cr:subField",
    "transform": "cr:transform",
}

LABEL_FIELDS: list[tuple[str, str, str]] = [
    ("id", "sc:Text", "$.properties.id"),
    ("event_class", "sc:Text", "$.properties.event_class"),
    ("status", "sc:Text", "$.properties.status"),
    ("window_start", "sc:Date", "$.properties.date_window.start"),
    ("window_end", "sc:Date", "$.properties.date_window.end"),
    ("area_ha", "sc:Float", "$.properties.area_ha"),
    ("evidence_source", "sc:Text", "$.properties.evidence_source"),
]


def _repo_relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _tracked(path: Path, root: Path) -> bool:
    """True when git tracks the file, so the repository URL will serve it."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--error-unmatch", _repo_relative(path, root)],
            capture_output=True,
            check=False,
        )
    except OSError:
        return False
    return result.returncode == 0


def _benchmark_entries(benchmarks: Path) -> list[dict[str, Any]]:
    """Each benchmark directory with an AOI, and the label files its configs name."""
    entries = []
    for aoi in sorted(benchmarks.glob("*/aoi.yaml")):
        directory = aoi.parent
        meta = yaml.safe_load(aoi.read_text()) or {}
        labels: list[Path] = []
        stores: list[str] = []
        for config in sorted(directory.glob("*.yaml")):
            if config.name == "aoi.yaml":
                continue
            data = yaml.safe_load(config.read_text()) or {}
            if not isinstance(data, dict):
                continue
            if isinstance(data.get("labels"), str):
                path = (directory / data["labels"]).resolve()
                if path not in labels:
                    labels.append(path)
            if isinstance(data.get("stack_store"), str) and data["stack_store"] not in stores:
                stores.append(data["stack_store"])
        entries.append(
            {
                "name": directory.name,
                "dir": directory,
                "description": str(meta.get("description", "")).strip(),
                "synthetic": meta.get("biome") == "synthetic",
                "labels": labels,
                "stores": stores,
            }
        )
    return entries


RAI_FIELDS = [
    "dataCollection",
    "hasSyntheticData",
    "dataLimitations",
    "dataBiases",
    "dataUseCases",
    "dataSocialImpact",
    "personalSensitiveInformation",
]


def build_croissant(
    benchmarks: Path,
    citation: Path,
    *,
    rai: Path | None = None,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Croissant 1.0 metadata for the benchmark suite.

    Label files that exist locally are listed as FileObjects with their sha256
    and described by a RecordSet; coherence stacks are FileSets, since a Zarr
    store is a directory. Benchmarks whose labels are not built yet are still
    named, so the metadata never implies more data than is on disk.
    """
    cite = yaml.safe_load(citation.read_text()) or {}
    repo = str(cite.get("repository-code", "")).rstrip("/")
    base = (base_url or f"{repo}/raw/main").rstrip("/")
    root = benchmarks.parent.resolve()
    authors = [
        {
            "@type": "sc:Person",
            "name": f"{a.get('given-names', '')} {a.get('family-names', '')}".strip(),
        }
        for a in cite.get("authors", [])
    ]
    distribution: list[dict[str, Any]] = []
    record_sets: list[dict[str, Any]] = []
    described: list[str] = []
    for bench in _benchmark_entries(benchmarks):
        described.append(f"{bench['name']}: {bench['description'] or 'no description'}")
        for store in bench["stores"]:
            store_rel = _repo_relative((bench["dir"] / store).resolve(), root)
            distribution.append(
                {
                    "@type": "cr:FileSet",
                    "@id": f"{bench['name']}/{Path(store).name}",
                    "name": f"{bench['name']}/{Path(store).name}",
                    "description": (
                        "Coherence stack (Zarr store, one array per pair); built locally, "
                        "not hosted."
                    ),
                    "encodingFormat": "application/x-zarr",
                    "includes": f"{store_rel}/**",
                }
            )
        for label_path in bench["labels"]:
            if not label_path.exists():
                continue
            rel = _repo_relative(label_path, root)
            file_id = f"{bench['name']}/{label_path.name}"
            hosted = _tracked(label_path, root)
            distribution.append(
                {
                    "@type": "cr:FileObject",
                    "@id": file_id,
                    "name": file_id,
                    "description": "Event labels (GeoJSON FeatureCollection)."
                    + ("" if hosted else " Generated by the benchmark's script, not hosted."),
                    # A file in the repository is fetched from it; a generated one is
                    # named by its path in a checkout after `make` has written it.
                    "contentUrl": f"{base}/{rel}" if hosted else rel,
                    "encodingFormat": "application/geo+json",
                    "sha256": sha256_file(label_path),
                }
            )
            record_id = f"{file_id}#events"
            record_sets.append(
                {
                    "@type": "cr:RecordSet",
                    "@id": record_id,
                    "name": record_id,
                    "description": f"One record per labelled event in {bench['name']}.",
                    "field": [
                        {
                            "@type": "cr:Field",
                            "@id": f"{record_id}/{name}",
                            "name": name,
                            "dataType": dtype,
                            "source": {
                                "fileObject": {"@id": file_id},
                                "extract": {"jsonPath": path},
                            },
                        }
                        for name, dtype, path in LABEL_FIELDS
                    ],
                }
            )
    rai_fields: dict[str, Any] = {}
    if rai is not None and rai.exists():
        loaded = yaml.safe_load(rai.read_text()) or {}
        rai_fields = {f"rai:{key}": loaded[key] for key in RAI_FIELDS if key in loaded}
    return {
        "@context": CROISSANT_CONTEXT,
        "@type": "sc:Dataset",
        "conformsTo": "http://mlcommons.org/croissant/1.0",
        "name": "understory-benchmarks",
        "description": (
            str(cite.get("title", "Understory benchmarks"))
            + ". Benchmarks: "
            + "; ".join(described)
        ),
        "citeAs": str(cite.get("title", "")),
        "creator": authors,
        "license": "https://www.apache.org/licenses/LICENSE-2.0",
        "url": repo,
        "version": str(cite.get("version", "0.0.0")),
        "isLiveDataset": False,
        "keywords": list(cite.get("keywords", [])),
        "distribution": distribution,
        "recordSet": record_sets,
        **rai_fields,
    }


def validate_croissant(document: dict[str, Any]) -> list[str]:
    """Structural checks a reviewer's loader would trip on first."""
    problems: list[str] = []
    for key in (
        "@context",
        "@type",
        "conformsTo",
        "name",
        "description",
        "license",
        "url",
        "distribution",
    ):
        if key not in document:
            problems.append(f"missing {key}")
    for key in RAI_FIELDS:
        if f"rai:{key}" not in document:
            problems.append(f"missing rai:{key}")
    ids = [d.get("@id") for d in document.get("distribution", [])]
    if len(ids) != len(set(ids)):
        problems.append("duplicate distribution @id")
    for item in document.get("distribution", []):
        if item.get("@type") == "cr:FileObject":
            if not item.get("contentUrl") or not item.get("sha256"):
                problems.append(f"{item.get('@id')}: FileObject needs contentUrl and sha256")
        elif item.get("@type") == "cr:FileSet":
            if not item.get("includes"):
                problems.append(f"{item.get('@id')}: FileSet needs includes")
        else:
            problems.append(f"{item.get('@id')}: unknown distribution type")
    known = set(ids)
    for record in document.get("recordSet", []):
        for fld in record.get("field", []):
            ref = fld.get("source", {}).get("fileObject", {}).get("@id")
            if ref not in known:
                problems.append(f"{fld.get('@id')}: source {ref} not in distribution")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="understory-paper", description=(__doc__ or "").split("\n")[0]
    )
    sub = parser.add_subparsers(dest="command", required=True)
    figures = sub.add_parser("figures", help="draw paper figures from benchmark reports")
    figures.add_argument("--benchmarks", type=Path, default=Path("benchmarks"))
    figures.add_argument("--out", type=Path, default=Path("paper/figures"))
    figures.add_argument(
        "--require-all", action="store_true", help="exit 1 if any report is missing"
    )
    crois = sub.add_parser("croissant", help="write Croissant metadata for the benchmarks")
    crois.add_argument("--benchmarks", type=Path, default=Path("benchmarks"))
    crois.add_argument("--citation", type=Path, default=Path("CITATION.cff"))
    crois.add_argument("--rai", type=Path, default=Path("paper/rai.yaml"))
    crois.add_argument("--base-url", default=None)
    crois.add_argument("--out", type=Path, default=Path("paper/croissant.json"))
    args = parser.parse_args(argv)

    if args.command == "figures":
        manifest = build_figures(args.benchmarks, args.out)
        missing = [f["name"] for f in manifest["figures"] if f["status"] == "missing"]
        for entry in manifest["figures"]:
            print(f"{entry['name']}: {entry['status']}")
        if missing and args.require_all:
            print(f"missing reports for: {', '.join(missing)}", file=sys.stderr)
            return 1
        return 0

    document = build_croissant(args.benchmarks, args.citation, rai=args.rai, base_url=args.base_url)
    problems = validate_croissant(document)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(document, indent=2) + "\n")
    print(
        f"{args.out}: {len(document['distribution'])} distribution entries, "
        f"{len(document['recordSet'])} record sets"
    )
    for problem in problems:
        print(f"problem: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

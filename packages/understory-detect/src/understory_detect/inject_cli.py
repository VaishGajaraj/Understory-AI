"""understory-inject: injection characterization for every detector on a stack.

    uv run understory-inject benchmarks/synthetic-injection/config.yaml

Writes a JSON report (every implant outcome, detection probability by class,
minimum detectable area, threshold sweep) and a Markdown twin. Implants are
placed once and shared by every detector and threshold, so differences between
rows are paired comparisons on identical clearings.
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Any

import numpy as np
import yaml
from pydantic import BaseModel, Field
from understory_core.aoi import AreaOfInterest
from understory_core.logutil import setup_logging
from understory_core.stack import CoherenceStack

from understory_detect.cli import _atomic_write_text, resolve_config_paths
from understory_detect.detectors import build_detector
from understory_detect.injection import (
    ImplantGrid,
    ImplantOutcome,
    exclusion_mask,
    expand_grid,
    implant,
    implant_event,
    place_implants,
    score_trial,
    stack_area_km2,
    with_coherence,
)
from understory_detect.interface import Detection
from understory_detect.physics import resolve_looks
from understory_detect.scoring import MatchingTolerances

logger = logging.getLogger(__name__)

RELIABLE = 0.9  # detection probability that counts as "reliably detected"


class DetectorSpec(BaseModel):
    name: str
    config: dict = Field(default_factory=dict)


class InjectionConfig(BaseModel):
    name: str
    aoi: str
    stack_store: str
    detectors: list[DetectorSpec]
    grid: ImplantGrid = Field(default_factory=ImplantGrid)
    # Settings to sweep, as dotted keys into each detector's config, e.g.
    # {"baseline.anomaly_sigma": 2.5} or {"filters.min_cluster_pixels": 6}.
    # Each entry is one run per detector; empty = each detector as configured.
    # Detectors without that setting (reference-replay) run once, as configured.
    sweep: list[dict[str, float]] = Field(default_factory=list)
    spacing_px: int = Field(default=20, ge=6)
    looks_effective: float | None = Field(default=None, gt=1)
    seed: int = 0
    report_out: str
    synthetic: bool = False


def setting_label(overrides: dict[str, float]) -> str:
    return (
        ", ".join(f"{k.rsplit('.', 1)[-1]}={v:g}" for k, v in overrides.items()) or "as configured"
    )


def apply_overrides(det_config: dict, overrides: dict[str, float]) -> dict:
    out = copy.deepcopy(det_config)
    for dotted, value in overrides.items():
        *parents, leaf = dotted.split(".")
        node = out
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = int(value) if float(value).is_integer() and "pixels" in leaf else value
    return out


def _runs(config: InjectionConfig) -> list[tuple[str, str, dict]]:
    """(detector, setting label, detector config) for every run in the sweep."""
    runs = []
    for spec in config.detectors:
        sweepable = spec.name != "reference-replay" and config.sweep
        for overrides in config.sweep if sweepable else [{}]:
            runs.append(
                (spec.name, setting_label(overrides), apply_overrides(spec.config, overrides))
            )
    return runs


def run_injection(config_path: Path) -> dict[str, Any]:
    with open(config_path) as f:
        config = InjectionConfig.model_validate(yaml.safe_load(f))
    base = config_path.parent
    aoi = AreaOfInterest.from_yaml(base / config.aoi)
    stack = CoherenceStack.open(base / config.stack_store, aoi)
    coherence = stack.coherence.load().values
    n_time = coherence.shape[0]
    rng = np.random.default_rng(config.seed)
    tolerances = MatchingTolerances()
    looks = None
    try:
        looks = resolve_looks(stack.dataset.attrs, config.looks_effective)
    except ValueError:
        logger.info("no effective looks known: implants shift observed coherence")

    runs = []
    for name, setting, det_config in _runs(config):
        detector = build_detector(name, resolve_config_paths(det_config, base))
        background = detector.detect(stack)
        min_history = getattr(getattr(detector.config, "baseline", None), "min_history_pairs", 4)
        runs.append((name, setting, detector, background, min_history))
        logger.info("%s [%s]: %d background detections", name, setting, len(background))

    # Implants keep clear of what each detector finds at its *first* setting
    # (the reference). Looser settings' extra detections are background false
    # alarms on a quiet stack, and reported as such rather than avoided.
    reference_settings = {name: setting for name, setting, *_ in reversed(runs)}
    reference_background: list[Detection] = [
        d for name, setting, _, bg, _ in runs if reference_settings[name] == setting for d in bg
    ]
    exclude = exclusion_mask(reference_background, stack, margin_px=config.spacing_px // 2)
    valid = np.isfinite(coherence).all(axis=0)
    if stack.valid is not None:
        valid &= np.asarray(stack.valid.values, dtype=bool).reshape(valid.shape)
    first_onset = max(r[4] for r in runs) + 1
    onsets = (first_onset, n_time - 3)
    if onsets[0] > onsets[1]:
        raise ValueError(f"stack of {n_time} pairs is too short to implant after the baseline")

    remaining = expand_grid(config.grid)
    rounds = []
    while remaining:
        placed, remaining = place_implants(
            remaining, valid.shape, onsets, config.spacing_px, rng, exclude=exclude, valid=valid
        )
        if not placed:
            raise ValueError("no implant fits the stack: lower spacing_px or the grid sizes")
        values = implant(coherence, placed, config.grid, looks, rng)
        rounds.append((placed, with_coherence(stack, values)))
    logger.info("%d implants in %d round(s)", sum(len(p) for p, _ in rounds), len(rounds))

    xs, ys = stack.coherence["x"].values, stack.coherence["y"].values
    from understory_core.geodesy import pixel_area_ha

    px_ha = pixel_area_ha(xs, ys, stack.crs)
    outcomes: list[ImplantOutcome] = []
    unexplained: dict[tuple[str, str], int] = defaultdict(int)
    for name, setting, detector, background, _ in runs:
        for placed, injected in rounds:
            events = [implant_event(imp, stack) for imp in placed]
            latency, extra = score_trial(
                detector.detect(injected), background, placed, events, tolerances
            )
            unexplained[(name, setting)] += extra
            for imp in placed:
                outcomes.append(
                    ImplantOutcome(
                        detector=name,
                        setting=setting,
                        shape=imp.shape,
                        length_px=imp.length_px,
                        width_px=imp.width_px,
                        fill=imp.fill,
                        recovery=imp.recovery,
                        area_ha=round(imp.n_pixels * px_ha * imp.fill, 3),
                        detected=latency[imp.id] is not None,
                        latency_days=latency[imp.id],
                    )
                )

    area_km2 = stack_area_km2(stack)
    sweep = []
    for name, setting, _, background, _ in runs:
        rows = [o for o in outcomes if o.detector == name and o.setting == setting]
        sweep.append(
            {
                "detector": name,
                "setting": setting,
                "implant_recall": round(sum(o.detected for o in rows) / len(rows), 3),
                "background_per_100km2_per_pass": round(
                    len(background) / (area_km2 / 100.0) / n_time, 4
                ),
                "unexplained_new_detections": unexplained[(name, setting)],
            }
        )
    return {
        "name": config.name,
        "synthetic": config.synthetic,
        "stack": {"pairs": n_time, "area_km2": round(area_km2, 2), "pixel_ha": round(px_ha, 4)},
        "noise_method": config.grid.method
        if config.grid.method != "auto"
        else ("resimulate" if looks else "shift"),
        "looks_effective": looks,
        "grid": config.grid.model_dump(mode="json"),
        "classes": summarize(outcomes),
        "min_detectable_area": min_detectable(outcomes),
        "threshold_sweep": sweep,
        "outcomes": [o.model_dump(mode="json") for o in outcomes],
        "report_out": str(base / config.report_out),
    }


def _key(o: ImplantOutcome) -> tuple:
    """Implant class: blobs of every size are one class, lines one per width."""
    width = o.width_px if o.shape == "line" else None
    return (o.detector, o.setting, o.shape, width, o.recovery, o.fill)


def summarize(outcomes: list[ImplantOutcome]) -> list[dict[str, Any]]:
    groups: dict[tuple, list[ImplantOutcome]] = defaultdict(list)
    for o in outcomes:
        groups[(*_key(o), o.length_px)].append(o)
    rows = []
    for (det, setting, shape_, width, recovery, fill, length), group in sorted(
        groups.items(), key=lambda kv: tuple(str(v) for v in kv[0])
    ):
        lat = [o.latency_days for o in group if o.latency_days is not None]
        rows.append(
            {
                "detector": det,
                "setting": setting,
                "shape": shape_,
                "width_px": width,
                "length_px": length,
                "fill": fill,
                "recovery": recovery,
                "area_ha": group[0].area_ha,
                "n": len(group),
                "p_detect": round(sum(o.detected for o in group) / len(group), 3),
                "median_latency_days": median(lat) if lat else None,
            }
        )
    return rows


def min_detectable(outcomes: list[ImplantOutcome]) -> list[dict[str, Any]]:
    """Smallest area from which every larger size class is detected reliably."""
    by_class: dict[tuple, dict[float, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for o in outcomes:
        by_class[_key(o)][o.area_ha].append(o.detected)
    rows = []
    for key, by_area in sorted(by_class.items(), key=lambda kv: tuple(str(v) for v in kv[0])):
        floor = None
        for area in sorted(by_area, reverse=True):
            hits = by_area[area]
            if sum(hits) / len(hits) >= RELIABLE:
                floor = area
            else:
                break
        det, setting, shape_, width, recovery, fill = key
        rows.append(
            {
                "detector": det,
                "setting": setting,
                "shape": shape_,
                "width_px": width,
                "fill": fill,
                "recovery": recovery,
                "min_area_ha": floor,
            }
        )
    return rows


def render_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Injection characterization: {report['name']}", ""]
    if report["synthetic"]:
        lines += ["Synthetic stack: scaffolding, not a claim.", ""]
    stack = report["stack"]
    lines += [
        f"{stack['pairs']} pairs, {stack['area_km2']} km², pixel {stack['pixel_ha']} ha; "
        f"implant noise: {report['noise_method']}.",
        "",
        "## Threshold sweep",
        "",
        "| Detector | Setting | Implant recall | Background /100 km²/pass | Unexplained new |",
        "|---|---|---|---|---|",
    ]
    for r in report["threshold_sweep"]:
        lines.append(
            f"| {r['detector']} | {r['setting']} | {r['implant_recall']} | "
            f"{r['background_per_100km2_per_pass']} | {r['unexplained_new_detections']} |"
        )
    floors = report["min_detectable_area"]
    fills = sorted({r["fill"] for r in floors}, reverse=True)
    pivot: dict[tuple, dict[float, Any]] = defaultdict(dict)
    for r in floors:
        pivot[(r["detector"], r["setting"], r["shape"], r["width_px"], r["recovery"])][
            r["fill"]
        ] = r["min_area_ha"]
    lines += [
        "",
        f"## Minimum detectable cleared area, ha (P(detect) ≥ {RELIABLE}; — = not reached)",
        "",
        "| Detector | Setting | Shape | Width px | Recovery | "
        + " | ".join(f"fill {f:g}" for f in fills)
        + " |",
        "|---|---|---|---|---|" + "---|" * len(fills),
    ]
    for (det, setting, shape_, width, recovery), by_fill in pivot.items():
        cells = ["—" if by_fill.get(f) is None else f"{by_fill[f]:g}" for f in fills]
        lines.append(
            f"| {det} | {setting} | {shape_} | {width or '—'} | {recovery} | "
            + " | ".join(cells)
            + " |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="understory-inject", description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    setup_logging(2 if args.verbose else 0)
    report = run_injection(args.config)
    out = Path(report.pop("report_out"))
    out.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_text(out, json.dumps(report, indent=2) + "\n")
    _atomic_write_text(out.with_suffix(".md"), render_markdown(report))
    print(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())

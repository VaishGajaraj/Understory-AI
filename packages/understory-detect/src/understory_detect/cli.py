"""understory-bench: run a full benchmark from a single config file.

The design target: the entire benchmark runs from one command on a cloud VM,
and a full run costs tens of dollars, not thousands — a benchmark nobody can
afford to reproduce is not a benchmark.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from datetime import UTC, date, datetime, timedelta
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, ValidationError
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry
from understory_core.aoi import AreaOfInterest
from understory_core.decorrelation import CLASS_PRIORS, DEFAULT_CLASS, predict_coherence
from understory_core.logutil import setup_logging
from understory_core.priors import builtin_priors
from understory_core.stack import CoherenceStack
from understory_labels import __version__ as labels_version
from understory_labels.events import DisturbanceEvent, load_collection

from understory_detect import kill_criteria
from understory_detect.detectors import build_detector
from understory_detect.report import render_markdown
from understory_detect.scoring import MatchingTolerances, score

METHODOLOGY_VERSION = "0.1.14"
# 2 adds the radiometric and geometric provenance block: without looks,
# baseline, and DEM identity a coherence number cannot be interpreted, so the
# report carries them rather than referring to a stack that may move.
# See docs/PROVENANCE.md.
REPORT_SCHEMA_VERSION = "2"


class BenchmarkConfig(BaseModel):
    """One benchmark = one AOI + one date window + one detector + one label set."""

    schema_version: Literal["1"] = "1"
    name: str
    application: str = "forest-disturbance"
    aoi: str  # path to an AOI yaml, relative to the config file
    start: str  # ISO date
    end: str  # ISO date
    detector: str = "v0-filters"
    detector_config: dict = Field(default_factory=dict)
    labels: str  # path to a label collection (GeoJSON), relative to the config file
    stack_store: str  # path to the coherence stack (Zarr), relative to the config file
    report_out: str  # where to write the report JSON, relative to the config file
    # Synthetic benchmarks exercise the pipeline; their kill-criteria passes
    # are scaffolding, never claims, and reports say so.
    synthetic: bool = False


# Detector settings that name files or folders. A relative value resolves
# against the benchmark config's own directory, as aoi/labels/stack_store do.
PATH_KEYS = frozenset({"granule_dir", "priors"})


def resolve_config_paths(detector_config: dict, base: Path) -> dict:
    resolved = dict(detector_config)
    for key in PATH_KEYS & resolved.keys():
        path = Path(resolved[key])
        resolved[key] = str(path if path.is_absolute() else base / path)
    return resolved


def run_benchmark(config_path: Path) -> dict:
    """Open stack -> detect -> score -> kill-criteria verdict -> report + alerts."""
    with open(config_path) as f:
        config = BenchmarkConfig.model_validate(yaml.safe_load(f))
    base = config_path.parent

    try:
        aoi = AreaOfInterest.from_yaml(base / config.aoi)
        all_labels = load_collection(base / config.labels)
        start, end = date.fromisoformat(config.start), date.fromisoformat(config.end)
    except (ValueError, KeyError) as e:
        raise BenchmarkInputError(str(e)) from e
    tolerances = MatchingTolerances()
    labels, scope = labels_in_scope(
        all_labels,
        aoi.shape,
        start,
        end,
        tolerances.temporal_window_days,
        tolerances.max_centroid_distance_m,
    )

    store = base / config.stack_store
    if not store.exists():
        raise FileNotFoundError(
            f"coherence stack not found at {store} — for the toy benchmark run "
            "`uv run python scripts/make_toy_stack.py` first; real benchmarks "
            "build stacks via understory_core (see docs/DATA_ACCESS.md)"
        )
    stack = CoherenceStack.open(store, aoi)

    detector = build_detector(
        config.detector, resolve_config_paths(config.detector_config or {}, base)
    )
    detections = detector.detect(stack)

    report = score(
        detections,
        labels,
        tolerances,
        benchmark=config.name,
        detector=detector.name,
        detector_version=detector.version,
        labels_version=labels_version,
        methodology_version=METHODOLOGY_VERSION,
    )
    verdict = kill_criteria.evaluate(report, synthetic=config.synthetic)

    report_dict = report.model_dump(mode="json")
    report_dict["detector_config"] = detector.config.model_dump(mode="json")
    report_dict["kill_criteria"] = verdict.model_dump(mode="json")
    diagnostics = getattr(detector, "diagnostics", None)
    report_dict["diagnostics"] = diagnostics.model_dump(mode="json") if diagnostics else None
    report_dict["detections"] = [d.model_dump(mode="json") for d in detections]
    report_dict["run"] = {
        "report_schema_version": REPORT_SCHEMA_VERSION,
        "config_schema_version": config.schema_version,
        "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        # The files the config points at, so a report pins its inputs and an
        # edited label file cannot hide behind an unchanged config.
        "input_sha256": _input_hashes(config, base),
        "labels_in_scope": scope,
        "generated_at": datetime.now(UTC).isoformat(),
        "application": config.application,
        "software_version": _software_version(),
        "stack": _stack_manifest(stack, detector),
    }

    out = base / config.report_out
    _atomic_write_text(out, json.dumps(report_dict, indent=2) + "\n")

    # Human-readable twin of the JSON — publishable tables are generated, never
    # hand-assembled.
    md_out = out.with_suffix(".md")
    _atomic_write_text(md_out, render_markdown(report_dict))

    # QGIS-loadable alert layer next to the report — the format partners
    # already use, per the theory of change.
    alerts_out = out.with_name(f"{config.name}-alerts.geojson")
    _atomic_write_text(
        alerts_out, json.dumps(detections_to_geojson(detections, report), indent=2) + "\n"
    )
    return report_dict


class BenchmarkInputError(ValueError):
    """A config or input file the benchmark cannot use (not a bug in the code)."""


def labels_in_scope(
    labels: list[DisturbanceEvent],
    aoi: BaseGeometry,
    start: date,
    end: date,
    window_days: int,
    distance_m: float = 0.0,
) -> tuple[list[DisturbanceEvent], dict[str, int]]:
    """The labels a run over ``aoi`` from ``start`` to ``end`` could have matched.

    A label farther from the area than the matching distance, or whose date
    window (widened by the matching window) misses the benchmark's dates,
    cannot be matched by any detection from this stack; scored, it would count
    as a miss and pull recall and the size curve down for events the detector
    never saw. The area is widened generously (the longitude degree at the
    area's highest latitude), so no matchable label is dropped.
    """
    pad = timedelta(days=window_days)
    if distance_m > 0:
        lat = max(abs(aoi.bounds[1]), abs(aoi.bounds[3]))
        degrees = distance_m / 111_320.0 / max(math.cos(math.radians(lat)), 0.01)
        aoi = aoi.buffer(degrees)
    kept: list[DisturbanceEvent] = []
    tally = {"in_file": len(labels), "outside_area": 0, "outside_dates": 0}
    for label in labels:
        if not shape(label.geometry).intersects(aoi):
            tally["outside_area"] += 1
        elif label.date_window.end + pad < start or label.date_window.start - pad > end:
            tally["outside_dates"] += 1
        else:
            kept.append(label)
    tally["in_scope"] = len(kept)
    tally["confirmed_in_scope"] = sum(1 for label in kept if label.status == "confirmed")
    return kept, tally


def _input_hashes(config: BenchmarkConfig, base: Path) -> dict[str, str]:
    files = {"aoi": base / config.aoi, "labels": base / config.labels}
    priors = (config.detector_config or {}).get("priors")
    if priors:
        files["priors"] = Path(resolve_config_paths({"priors": priors}, base)["priors"])
    return {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in files.items()
        if path.is_file()
    }


def _software_version() -> str:
    try:
        return version("understory-detect")
    except PackageNotFoundError:  # pragma: no cover - editable installs normally provide metadata
        return "unknown"


def _json_safe(value: Any) -> Any:
    """Convert Zarr/xarray metadata into JSON-safe values without losing identity."""
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError):
        return str(value)


def _stack_manifest(stack: CoherenceStack, detector: Any = None) -> dict[str, Any]:
    fields = (
        "stack_schema_version",
        "aoi",
        "track",
        "frame",
        "flight_direction",
        "calibration_tiers",
        "n_pairs",
        "crs",
        "resolution_m",
        "polarization",
        "frequency",
        "granule_ids",
    )
    attrs = stack.dataset.attrs
    manifest = {field: _json_safe(attrs[field]) for field in fields if field in attrs}
    manifest["provenance"] = _provenance_block(attrs, detector)
    return manifest


def _provenance_block(attrs: dict[str, Any], detector: Any = None) -> dict[str, Any]:
    """Radiometry and geometry, copied into the report rather than referenced.

    A report that points at a stack for its looks and baselines is only as
    durable as that stack's filesystem path. These are the numbers a reader
    needs to interpret every coherence value behind the metrics, so they are
    embedded — including the nulls, which say "not measured", never "zero".
    """
    geometry = _json_loads(attrs.get("pair_geometry"), default=[])
    block: dict[str, Any] = {
        "looks_nominal": _json_safe(attrs.get("looks_nominal")),
        "looks_nominal_per_granule": _json_loads(
            attrs.get("looks_nominal_per_granule"), default={}
        ),
        "looks_effective": _json_safe(attrs.get("looks_effective")),
        "looks_effective_reason": _json_safe(attrs.get("looks_effective_reason")),
        "looks_effective_method": _json_safe(attrs.get("looks_effective_method")),
        "looks_effective_n_samples": _json_safe(attrs.get("looks_effective_n_samples")),
        "dem_ids": _json_safe(attrs.get("dem_ids")),
        "b_perp_gate_m": _json_safe(attrs.get("b_perp_gate_m")),
        "pair_geometry": geometry,
        "disqualified_pairs": _json_loads(attrs.get("disqualified_pairs"), default=[]),
        "predicted_coherence": _predicted_coherence(geometry, detector),
    }
    return block


def _predicted_coherence(
    geometry: list[dict[str, Any]], detector: Any = None
) -> list[dict[str, Any]]:
    """The gamma_pred band per pair, from the priors and class the detector used.

    Computed here rather than stored on the stack because it is a *derived*
    quantity: the priors behind it are versioned and re-fit, and a stack built
    last month must not silently carry last month's physics. A detector with
    its own prior set (v1-physics with a re-fit file) supplies its tau and
    ceiling; one without (v0-filters) gets the built-in priors. Each band names
    its class and prior version, so a reader knows which physics produced it.
    """
    priors = getattr(detector, "priors", None) or builtin_priors()
    land_cover_class = getattr(getattr(detector, "config", None), "land_cover_class", DEFAULT_CLASS)
    prior = priors.prior(land_cover_class)
    # The class the prior actually came from: the set's own, a built-in one, or forest.
    prior_class = (
        land_cover_class
        if land_cover_class in priors.classes or land_cover_class in CLASS_PRIORS
        else DEFAULT_CLASS
    )
    bands = []
    for record in geometry:
        if record.get("source") != "computed-from-orbit-ephemeris":
            continue
        predicted = predict_coherence(
            b_perp_m=float(record["b_perp_mid_m"]),
            temporal_baseline_days=float(record["temporal_baseline_days"]),
            land_cover_class=land_cover_class,
            tau_days=prior.tau_days,
            ceiling=prior.ceiling,
        )
        bands.append(
            {
                "granule_id": record["granule_id"],
                **predicted.model_dump(mode="json"),
                "land_cover_class": prior_class,
                "priors_version": priors.version,
            }
        )
    return bands


def _json_loads(raw: Any, *, default: Any) -> Any:
    """Attrs are stored as JSON strings in Zarr; report them as real JSON."""
    if raw is None:
        return default
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return default
    return _json_safe(raw)


def _atomic_write_text(path: Path, content: str) -> None:
    """Replace a complete artifact atomically so interrupted runs do not leave partial files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as temporary:
            # Named before writing, so a failed write still removes the file.
            temporary_path = Path(temporary.name)
            temporary.write(content)
            temporary.flush()
        temporary_path.replace(path)
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def detections_to_geojson(detections: list, report) -> dict:
    """Detections as a GeoJSON FeatureCollection, highest score first."""
    return {
        "type": "FeatureCollection",
        "properties": {
            "benchmark": report.benchmark,
            "detector": f"{report.detector} {report.detector_version}",
            "methodology_version": report.methodology_version,
        },
        "features": [
            {
                "type": "Feature",
                "geometry": d.geometry,
                "properties": {
                    "id": d.id,
                    "score": d.score,
                    "first_seen": d.first_seen.isoformat(),
                    "last_seen": d.last_seen.isoformat(),
                    "persistence_passes": d.persistence_passes,
                    "area_ha": d.area_ha,
                },
            }
            for d in sorted(detections, key=lambda d: -d.score)
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="understory-bench",
        description="Run an Understory benchmark end-to-end from a config file.",
    )
    parser.add_argument("config", type=Path, help="Path to a benchmark config.yaml")
    parser.add_argument("-v", "--verbose", action="count", default=0)
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    try:
        report = run_benchmark(args.config)
    except (FileNotFoundError, yaml.YAMLError, ValidationError, BenchmarkInputError) as e:
        # A config or input mistake: say what it is and exit 2, no traceback.
        # Any other error is a bug and keeps its traceback.
        print(f"{args.config}: {e}", file=sys.stderr)
        return 2

    summary = {k: v for k, v in report.items() if k != "detections"}
    print(json.dumps(summary, indent=2))
    verdict = kill_criteria.KillCriteriaVerdict.model_validate(report["kill_criteria"])
    print(
        f"\n{report['benchmark']}: precision {report['event_precision']:.2f}, "
        f"recall {report['event_recall']:.2f}, f1 {report['f1']:.2f} "
        f"({report['n_detections']} detections vs {report['n_events']} confirmed events)\n"
        + kill_criteria.format_table(verdict),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

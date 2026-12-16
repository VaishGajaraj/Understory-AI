"""``understory-priors``: re-fit decorrelation priors from a coherence stack.

    understory-priors fit STACK.zarr --aoi AOI.yaml --landcover WORLDCOVER.tif \\
        --version sierra-madre-t99-2026-07 --out priors/sierra-madre-t99.yaml

Without ``--landcover`` every valid pixel counts as one class (``--class``,
default tree-cover). Looks come from the stack's measured looks_effective
unless ``--looks`` overrides them. Pair baselines come from the stack's
per-pair geometry. Prints the gate-4 verdict and each class's tau, and
writes the prior set a v1-physics config can name with ``priors:``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from understory_core.aoi import AreaOfInterest
from understory_core.decorrelation import DEFAULT_CLASS
from understory_core.masks import _load_raster, _sample_onto_grid
from understory_core.priors import fit_priors, save_priors
from understory_core.stack import CoherenceStack

# ESA WorldCover v200 legend.
WORLDCOVER_CLASSES = {
    10: "tree-cover",
    20: "shrubland",
    30: "grassland",
    40: "cropland",
    50: "built-up",
    60: "bare-sparse",
    70: "snow-ice",
    80: "water",
    90: "herbaceous-wetland",
    95: "mangroves",
    100: "moss-lichen",
}


def pair_baselines(stack: CoherenceStack) -> tuple[list[float], list[float]]:
    """Temporal and perpendicular baseline per pair from the stack's geometry."""
    raw = stack.dataset.attrs.get("pair_geometry")
    records = json.loads(raw) if isinstance(raw, str) else (raw or [])
    n_pairs = stack.coherence.sizes["time"]
    if len(records) != n_pairs:
        raise ValueError(
            f"stack carries geometry for {len(records)} of {n_pairs} pairs; "
            "fitting decorrelation needs every pair's temporal baseline"
        )
    return (
        [float(r["temporal_baseline_days"]) for r in records],
        [float(r.get("b_perp_mid_m") or 0.0) for r in records],
    )


def class_masks(
    stack: CoherenceStack, landcover: Path | None, single_class: str
) -> dict[str, np.ndarray]:
    coherence = stack.coherence
    valid = np.ones((coherence.sizes["y"], coherence.sizes["x"]), dtype=bool)
    if "valid" in stack.dataset:
        valid_var = stack.dataset["valid"]
        valid = np.asarray(valid_var.isel(time=0) if "time" in valid_var.dims else valid_var, bool)
    if landcover is None:
        return {single_class: valid}
    codes = _sample_onto_grid(_load_raster(landcover, name="landcover"), coherence).values
    return {
        name: valid & (codes == code)
        for code, name in WORLDCOVER_CLASSES.items()
        if np.any(valid & (codes == code))
    }


def resolve_looks(stack: CoherenceStack, override: float | None) -> float:
    if override is not None:
        return override
    measured = stack.dataset.attrs.get("looks_effective")
    if measured is None:
        raise SystemExit(
            "the stack has no measured looks_effective; pass --looks, or measure it with "
            "CoherenceStack.with_effective_looks (nominal looks bias the de-biasing)"
        )
    return float(measured)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="understory-priors", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    fit = sub.add_parser("fit", help="re-fit priors from a coherence stack")
    fit.add_argument("stack", type=Path)
    fit.add_argument("--aoi", type=Path, required=True)
    fit.add_argument("--landcover", type=Path)
    fit.add_argument("--class", dest="single_class", default=DEFAULT_CLASS)
    fit.add_argument("--looks", type=float)
    fit.add_argument("--version", required=True, help="name recorded in every report")
    fit.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    stack = CoherenceStack.open(args.stack, AreaOfInterest.from_yaml(args.aoi))
    temporal, b_perp = pair_baselines(stack)
    looks = resolve_looks(stack, args.looks)
    priors = fit_priors(
        np.asarray(stack.coherence.values, dtype=float),
        class_masks(stack, args.landcover, args.single_class),
        temporal_baseline_days=temporal,
        b_perp_m=b_perp,
        looks=looks,
        version=args.version,
        source=f"fit from {args.stack.name} ({len(temporal)} pairs, {looks:g} looks)",
    )
    save_priors(priors, args.out)
    print(f"gate 4: {priors.gate4}")
    for fit_record in priors.fits:
        prior = priors.classes[fit_record.land_cover_class]
        print(
            f"{fit_record.land_cover_class}: tau {prior.tau_days:g} d, ceiling {prior.ceiling:g}, "
            f"floor fraction {fit_record.fraction_near_floor_shortest} ({fit_record.tau_note})"
        )
    print(f"environmental sigma: {priors.environmental_sigma}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

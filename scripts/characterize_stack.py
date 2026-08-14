"""Characterize a coherence stack: per-pair distributions by land-cover class.

The first-light instrument for a real-data stack, and the executable form of
the flat-result diagnostics ladder:

  1. layer identity — what HDF5 dataset path fed the stack (re-derived from a
     cached granule when available), plus the frozen resolution/pol/frequency.
  2. CRS — the stack's actual CRS and the land-cover source CRS; the class
     raster is reprojected onto the stack grid, never assumed geographic.
  3. spatial structure — flat (estimator/ingest bug) vs structured (signal):
     lag-1 spatial autocorrelation and a block-variance ratio per pair.
  4. physical contrast — coherence over stable ground (built-up/bare) vs
     water: stable should sit high, water at the estimator noise floor. If
     they are similar, something upstream is wrong.

Output is machine-generated JSON (histograms included) for reports; never
hand-assembled. Runs without land cover (global stats + structure only).

Usage:
    uv run python scripts/characterize_stack.py data/scratch/sierra-madre-t99.zarr \\
        --aoi benchmarks/sierra-madre-t99/aoi.yaml \\
        --landcover data/scratch/worldcover-sierra-madre-t99.tif \\
        --cache-dir data/scratch/granules \\
        --out benchmarks/sierra-madre-t99/reports/stack-characterization.json
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from understory_core.aoi import AreaOfInterest
from understory_core.masks import _load_raster, _sample_onto_grid
from understory_core.stack import CoherenceStack

CHARACTERIZATION_SCHEMA_VERSION = "1"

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
STABLE_GROUND_CLASSES = (50, 60)
WATER_CLASS = 80
HISTOGRAM_BINS = 64


def distribution(values: np.ndarray) -> dict | None:
    """Summary statistics + a fixed-bin histogram over [0, 1]."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return None
    quantiles = np.quantile(finite, [0.05, 0.25, 0.5, 0.75, 0.95])
    counts, _ = np.histogram(finite, bins=HISTOGRAM_BINS, range=(0.0, 1.0))
    return {
        "n": int(values.size),
        "n_finite": int(finite.size),
        "nan_fraction": round(1.0 - finite.size / values.size, 4),
        "mean": round(float(finite.mean()), 4),
        "std": round(float(finite.std()), 4),
        "p5": round(float(quantiles[0]), 4),
        "p25": round(float(quantiles[1]), 4),
        "p50": round(float(quantiles[2]), 4),
        "p75": round(float(quantiles[3]), 4),
        "p95": round(float(quantiles[4]), 4),
        "histogram_bins": HISTOGRAM_BINS,
        "histogram_range": [0.0, 1.0],
        "histogram_counts": counts.tolist(),
    }


def lag1_autocorrelation(field: np.ndarray, axis: int) -> float | None:
    """Pearson correlation between the field and itself shifted one pixel."""
    a = np.take(field, np.arange(field.shape[axis] - 1), axis=axis)
    b = np.take(field, np.arange(1, field.shape[axis]), axis=axis)
    paired = np.isfinite(a) & np.isfinite(b)
    if paired.sum() < 1000:
        return None
    return round(float(np.corrcoef(a[paired], b[paired])[0, 1]), 4)


def block_variance_ratio(field: np.ndarray, block: int = 16) -> float | None:
    """Variance of block means over the white-noise expectation (~1 if flat).

    For spatially independent noise, var(mean of k pixels) = var(pixel) / k;
    a ratio far above 1 means the field carries spatial structure at scales
    >= the block size.
    """
    ny, nx = field.shape
    ny_b, nx_b = ny // block, nx // block
    if ny_b < 4 or nx_b < 4:
        return None
    trimmed = field[: ny_b * block, : nx_b * block]
    blocks = trimmed.reshape(ny_b, block, nx_b, block).transpose(0, 2, 1, 3)
    blocks = blocks.reshape(ny_b * nx_b, block * block)
    counts = np.isfinite(blocks).sum(axis=1)
    full = counts == block * block
    if full.sum() < 16:
        return None
    means = np.nanmean(blocks[full], axis=1)
    pixel_variance = float(np.nanvar(blocks[full]))
    if pixel_variance == 0.0:
        return None
    expected = pixel_variance / (block * block)
    return round(float(np.var(means)) / expected, 2)


def layer_identity(stack: CoherenceStack, cache_dir: Path | None) -> dict:
    attrs = stack.dataset.attrs
    identity = {
        field: attrs.get(field)
        for field in (
            "aoi",
            "track",
            "frame",
            "flight_direction",
            "calibration_tiers",
            "resolution_m",
            "polarization",
            "frequency",
            "granule_ids",
        )
    }
    identity["crs"] = stack.crs
    # Re-derive the literal HDF5 dataset path from a cached granule so the
    # "which layer actually fed this stack" question has a checkable answer.
    identity["hdf5_dataset_path"] = None
    granule_ids = attrs.get("granule_ids") or []
    if cache_dir is not None and granule_ids:
        candidate = Path(cache_dir) / f"{granule_ids[0]}.h5"
        if candidate.exists():
            import h5py
            from understory_core.ingest import _find_coherence_dataset

            with h5py.File(candidate, "r") as h5:
                identity["hdf5_dataset_path"] = _find_coherence_dataset(
                    h5,
                    resolution_m=int(attrs["resolution_m"]),
                    polarization=str(attrs["polarization"]),
                    frequency=str(attrs["frequency"]),
                )
    return identity


def characterize(
    stack: CoherenceStack,
    landcover_path: Path | None,
    cache_dir: Path | None,
) -> dict:
    coherence = stack.coherence
    classes = None
    landcover_crs = None
    if landcover_path is not None:
        landcover = _load_raster(landcover_path, name="landcover")
        landcover_crs = str(getattr(landcover.rio, "crs", None) or landcover.attrs.get("crs"))
        classes = _sample_onto_grid(landcover, coherence).values.astype(np.int32)

    pairs = []
    for index in range(coherence.sizes["time"]):
        step = coherence.isel(time=index)
        field = np.asarray(step.values, dtype=np.float32)
        timestamp = str(np.datetime_as_string(step["time"].values, unit="s"))
        entry: dict = {
            "pair_index": index,
            "midpoint": timestamp,
            "all": distribution(field),
            "spatial_structure": {
                "lag1_autocorrelation_x": lag1_autocorrelation(field, axis=1),
                "lag1_autocorrelation_y": lag1_autocorrelation(field, axis=0),
                "block_variance_ratio_16px": block_variance_ratio(field),
            },
        }
        if classes is not None:
            by_class = {}
            for code, label in WORLDCOVER_CLASSES.items():
                member = classes == code
                if member.sum() == 0:
                    continue
                by_class[label] = distribution(field[member])
            entry["by_class"] = by_class

            stable = field[np.isin(classes, STABLE_GROUND_CLASSES)]
            water = field[classes == WATER_CLASS]
            stable_stats = distribution(stable)
            water_stats = distribution(water)
            contrast = None
            if stable_stats and water_stats:
                contrast = round(stable_stats["p50"] - water_stats["p50"], 4)
            entry["stable_vs_water"] = {
                "stable_ground": stable_stats,
                "water": water_stats,
                "median_contrast": contrast,
            }
        pairs.append(entry)

    class_pixel_counts = None
    if classes is not None:
        codes, counts = np.unique(classes, return_counts=True)
        class_pixel_counts = {
            WORLDCOVER_CLASSES.get(int(code), f"class-{int(code)}"): int(count)
            for code, count in zip(codes, counts, strict=True)
        }

    return {
        "schema_version": CHARACTERIZATION_SCHEMA_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "identity": layer_identity(stack, cache_dir),
        "crs_handling": {
            "stack_crs": stack.crs,
            "landcover_source_crs": landcover_crs,
            "landcover_resampled_onto_stack_grid": classes is not None,
        },
        "class_pixel_counts": class_pixel_counts,
        "pairs": pairs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stack", type=Path)
    parser.add_argument("--aoi", type=Path, required=True)
    parser.add_argument("--landcover", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    aoi = AreaOfInterest.from_yaml(args.aoi)
    stack = CoherenceStack.open(args.stack, aoi)
    result = characterize(stack, args.landcover, args.cache_dir)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")

    for pair in result["pairs"]:
        overall = pair["all"]
        structure = pair["spatial_structure"]
        print(
            f"pair {pair['pair_index']} {pair['midpoint']}: "
            f"median {overall['p50'] if overall else 'n/a'}, "
            f"lag1 acf x/y {structure['lag1_autocorrelation_x']}/"
            f"{structure['lag1_autocorrelation_y']}, "
            f"block-var ratio {structure['block_variance_ratio_16px']}"
        )
        if "stable_vs_water" in pair and pair["stable_vs_water"]["median_contrast"] is not None:
            print(
                f"  stable-vs-water median contrast: {pair['stable_vs_water']['median_contrast']}"
            )
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

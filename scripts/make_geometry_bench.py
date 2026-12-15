"""Generate the geometry-stress benchmark's stacks and truth labels.

Two scenes from understory_detect.synthetic: GEOMETRY_STRESS_SCENE (a missed
acquisition and a baseline excursion, with events starting on the stressed
passes) and GEOMETRY_CONTROL_SCENE (identical ground truth on a clean orbit).
Labels are generated from the planted truth and written next to the stacks,
not into the label library: they are fixtures, never observations.

Usage: uv run python scripts/make_geometry_bench.py [output_dir]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from understory_detect.synthetic import (
    GEOMETRY_CONTROL_SCENE,
    GEOMETRY_STRESS_SCENE,
    generate_scene,
    truth_features,
)

DEFAULT_OUT = Path(__file__).parents[1] / "benchmarks" / "synthetic-geometry" / "data"


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    for name, scene in (("stress", GEOMETRY_STRESS_SCENE), ("control", GEOMETRY_CONTROL_SCENE)):
        ds = generate_scene(scene)
        ds.to_zarr(out / f"{name}.zarr", mode="w")
        labels = {
            "type": "FeatureCollection",
            "description": (
                f"Synthetic truth for the geometry-{name} scene. Generated, not observed."
            ),
            "features": truth_features(scene),
        }
        (out / f"{name}-labels.geojson").write_text(json.dumps(labels, indent=2) + "\n")
        print(f"wrote {out / f'{name}.zarr'} {ds.coherence.shape}")


if __name__ == "__main__":
    main()

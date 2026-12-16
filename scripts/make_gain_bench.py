"""Generate the coherence-gain benchmark's stack and truth labels.

One scene, CLEARING_GAIN_SCENE from understory_detect.synthetic: forest at the
C-band estimator floor and clearings that raise coherence, at levels measured
from real Sentinel-1 data (results/public-coherence). Labels are generated from
the planted truth and written next to the stack: fixtures, never observations.

Usage: uv run python scripts/make_gain_bench.py [output_dir]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from understory_detect.synthetic import CLEARING_GAIN_SCENE, generate_scene, truth_features

DEFAULT_OUT = Path(__file__).parents[1] / "benchmarks" / "synthetic-gain" / "data"


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    ds = generate_scene(CLEARING_GAIN_SCENE)
    ds.to_zarr(out / "gain.zarr", mode="w")
    labels = {
        "type": "FeatureCollection",
        "description": "Synthetic truth for the coherence-gain scene. Generated, not observed.",
        "features": truth_features(CLEARING_GAIN_SCENE),
    }
    (out / "gain-labels.geojson").write_text(json.dumps(labels, indent=2) + "\n")
    print(f"wrote {out / 'gain.zarr'} {ds.coherence.shape}")


if __name__ == "__main__":
    main()

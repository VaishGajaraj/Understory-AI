"""Generate the priors benchmark's stack and truth labels.

A forest that decorrelates more slowly than the literature prior says
(tau = 40 days against the prior's 18), observed with missed acquisitions so
the stack holds 12-, 24-, 36- and 48-day pairs. Three clearings start on long
pairs, where a wrong tau mispredicts coherence most.

`understory-priors fit` must recover tau from this stack, and v1-physics
must do at least as well with the fitted priors as with the built-in ones.

Usage: uv run python scripts/make_priors_bench.py [output_dir]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from understory_detect.synthetic import (
    PlantedDisturbance,
    SceneConfig,
    generate_scene,
    truth_features,
)

DEFAULT_OUT = Path(__file__).parents[1] / "benchmarks" / "synthetic-priors" / "data"
TRUE_TAU_DAYS = 40.0
DAYS = [12, 12, 12, 24, 12, 12, 36, 12, 12, 24, 12, 48, 12, 12, 24, 12, 12, 12]

SLOW_FOREST_SCENE = SceneConfig(
    n_steps=len(DAYS),
    looks=50,
    base_coherence=0.55,
    temporal_sigma=0.02,
    temporal_baseline_days=DAYS,
    tau_days=TRUE_TAU_DAYS,
    disturbances=[
        PlantedDisturbance(
            id="clearing-24d",
            shape="blob",
            center=(0.25, 0.3),
            size_px=8,
            coherence=0.1,
            from_step=9,
        ),
        PlantedDisturbance(
            id="clearing-48d",
            shape="blob",
            center=(0.7, 0.3),
            size_px=8,
            coherence=0.1,
            from_step=11,
        ),
        PlantedDisturbance(
            id="road-24d",
            shape="line",
            center=(0.5, 0.75),
            size_px=40,
            width_px=3,
            coherence=0.1,
            from_step=14,
        ),
    ],
)


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    ds = generate_scene(SLOW_FOREST_SCENE)
    ds.to_zarr(out / "slow-forest.zarr", mode="w")
    labels = {
        "type": "FeatureCollection",
        "description": "Synthetic truth for the slow-forest priors scene. Generated, not observed.",
        "features": truth_features(SLOW_FOREST_SCENE),
    }
    (out / "slow-forest-labels.geojson").write_text(json.dumps(labels, indent=2) + "\n")
    print(f"wrote {out / 'slow-forest.zarr'} {ds.coherence.shape}")


if __name__ == "__main__":
    main()

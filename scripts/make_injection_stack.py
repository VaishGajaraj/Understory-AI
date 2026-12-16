"""Generate a quiet synthetic stack for the injection characterization.

No planted events: the injection harness adds its own. Finite looks and a
clean orbit, so implants are re-sampled through the estimator exactly as on a
real stack with measured looks. A fixture, never an observation.

Usage: uv run python scripts/make_injection_stack.py [output_dir]
"""

from __future__ import annotations

import sys
from pathlib import Path

from understory_detect.synthetic import SceneConfig, generate_scene

DEFAULT_OUT = Path(__file__).parents[1] / "benchmarks" / "synthetic-injection" / "data"

QUIET = SceneConfig(
    n_pixels=120,
    n_steps=14,
    looks=50,
    base_coherence=0.62,
    temporal_sigma=0.02,
    b_perp_m=[40.0] * 14,
    temporal_baseline_days=[12] * 14,
    disturbances=[],
)


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    ds = generate_scene(QUIET)
    ds.to_zarr(out / "quiet.zarr", mode="w")
    print(f"wrote {out / 'quiet.zarr'} {ds.coherence.shape}")


if __name__ == "__main__":
    main()

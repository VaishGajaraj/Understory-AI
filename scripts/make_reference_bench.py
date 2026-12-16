"""Generate the reference-replay benchmark: one stack, two detectors' inputs.

The stack and truth labels are the geometry-control scene. Beside them sits a
synthetic DIST-ALERT-S1 archive written in the real product's file layout:

- two MGRS tiles whose footprints overlap down the middle of the AOI, so the
  gap-clearing alert is published on both and must be merged, not counted
  twice;
- for each tile an older granule that must be ignored (DIST-ALERT layers are
  cumulative, only the newest per tile is read);
- alerts with known answers: gap-clearing confirmed 24 days after onset,
  baseline-clearing provisional 24 days after onset, the access road missed,
  a confirmed alert on the rejected rain transient, and a low-confidence alert
  that the default policy filters out.

So the replay must score exactly TP 2, FP 1, FN 1. Fixtures, never observations.

Usage: uv run python scripts/make_reference_bench.py [output_dir]
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from shapely.geometry import box, mapping
from understory_detect.synthetic import GEOMETRY_CONTROL_SCENE, generate_scene, truth_features
from understory_detect.synthetic_dist import FixtureAlert, write_dist_granule

DEFAULT_OUT = Path(__file__).parents[1] / "benchmarks" / "synthetic-reference" / "data"
CRS = "EPSG:32721"  # UTM 21S, the zone of the synthetic AOI


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    scene = GEOMETRY_CONTROL_SCENE
    generate_scene(scene).to_zarr(out / "stack.zarr", mode="w")
    truth = truth_features(scene)
    (out / "labels.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "description": "Synthetic truth for the reference-replay scene. Generated.",
                "features": truth,
            },
            indent=2,
        )
        + "\n"
    )

    by_id = {f["properties"]["id"]: f for f in truth}

    def onset(event_id: str) -> date:
        return date.fromisoformat(by_id[event_id]["properties"]["date_window"]["start"])

    hits = [
        FixtureAlert(by_id["gap-clearing"]["geometry"], onset("gap-clearing") + timedelta(24), 6),
        FixtureAlert(
            by_id["baseline-clearing"]["geometry"], onset("baseline-clearing") + timedelta(24), 5
        ),
        FixtureAlert(by_id["rain"]["geometry"], onset("rain") + timedelta(12), 6),
        FixtureAlert(
            mapping(box(-55.02, -7.02, -55.015, -7.015)), onset("gap-clearing") + timedelta(6), 3
        ),
    ]
    older = [FixtureAlert(by_id["gap-clearing"]["geometry"], onset("gap-clearing"), 4)]

    dist = out / "dist-s1"
    shutil.rmtree(dist, ignore_errors=True)
    west = (scene.lon_min - 0.01, scene.lat_min - 0.01, -54.995, scene.lat_max + 0.01)
    east = (-55.005, scene.lat_min - 0.01, scene.lon_max + 0.01, scene.lat_max + 0.01)
    last = datetime.combine(scene.pair_dates()[-1], datetime.min.time())
    for tile, bounds in (("21MXN", west), ("21MYN", east)):
        write_dist_granule(
            dist,
            product="S1",
            tile=tile,
            acquired=last - timedelta(days=60),
            crs=CRS,
            bounds_wgs84=bounds,
            alerts=older,
        )
        write_dist_granule(
            dist, product="S1", tile=tile, acquired=last, crs=CRS, bounds_wgs84=bounds, alerts=hits
        )
    print(f"wrote {out / 'stack.zarr'}, labels and {len(list(dist.glob('*.tif')))} DIST layers")


if __name__ == "__main__":
    main()

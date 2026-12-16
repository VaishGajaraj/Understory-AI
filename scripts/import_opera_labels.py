"""Turn downloaded OPERA DIST-ALERT-HLS layers into label records.

    uv run python scripts/import_opera_labels.py \\
        --aoi benchmarks/sierra-madre-t99/aoi.yaml \\
        --granules benchmarks/sierra-madre-t99/data/dist-hls \\
        --start 2026-06-01 --end 2026-08-31 \\
        --out benchmarks/sierra-madre-t99/data/opera-hls-labels.geojson

Confirmed alerts become ``confirmed`` records and first or provisional alerts
``candidate`` (see ``understory_labels.opera``). The output is validated
against the label schema before it is written. Only the optical HLS product is
accepted: radar alerts are scored as a detector, never used as labels.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

from understory_core.aoi import AreaOfInterest
from understory_core.opera_dist import (
    AlertPolicy,
    alert_polygons,
    merge_across_tiles,
    read_dist_raster,
)
from understory_detect.reference import find_granules
from understory_labels.opera import DEFAULT_LOOKBACK_DAYS, convert_alerts
from understory_labels.validate import validate_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--aoi", type=Path, required=True)
    parser.add_argument("--granules", type=Path, required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--biome", help="defaults to the AOI's biome")
    parser.add_argument("--lookback-days", type=int, default=DEFAULT_LOOKBACK_DAYS)
    parser.add_argument("--min-area-ha", type=float, default=0.5)
    args = parser.parse_args(argv)

    aoi = AreaOfInterest.from_yaml(args.aoi)
    # Labels keep every stage, low confidence included: candidates are cheap
    # to carry and only confirmed records count as positives in scoring.
    policy = AlertPolicy(min_confidence="low", min_stage="first", min_area_ha=args.min_area_ha)
    alerts = []
    for status_path, date_path in find_granules(args.granules, "HLS"):
        raster = read_dist_raster(status_path, date_path)
        alerts += alert_polygons(raster, policy, clip_to=aoi.shape, window=(args.start, args.end))
    alerts = merge_across_tiles(alerts, policy.date_gap_days)

    collection = convert_alerts(
        [a.model_dump(mode="json") for a in alerts],
        aoi_name=aoi.name,
        biome=args.biome or aoi.biome or "unspecified",
        lookback_days=args.lookback_days,
    )
    with tempfile.NamedTemporaryFile("w", suffix=".geojson", delete=False) as tmp:
        json.dump(collection, tmp)
    problems = validate_file(Path(tmp.name))
    Path(tmp.name).unlink()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(collection, indent=2) + "\n")
    statuses = [f["properties"]["status"] for f in collection["features"]]
    print(
        f"wrote {len(statuses)} records ({statuses.count('confirmed')} confirmed, "
        f"{statuses.count('candidate')} candidate) to {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

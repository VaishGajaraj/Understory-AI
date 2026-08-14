"""Build the ingest-gate run manifest for one frozen benchmark series.

The manifest is the auditable record the benchmark run stands on: per granule,
the identity the archive publishes (id, size, MD5), the *literal* archive
query strings that produced it (discovery search + per-granule CMR
verification query), and what is actually on local disk right now — HDF5
magic bytes, byte length, and a freshly computed MD5 — each compared against
the published values.

Gates per granule (all three must pass before a stack build may trust it):
  hdf5_magic  file begins \\x89HDF\\r\\n\\x1a\\n (an unauthenticated Earthdata
              fetch returns HTTP 200 with an HTML login page saved as .h5)
  size        on-disk bytes == CMR-published SizeInBytes
  md5         on-disk MD5   == CMR-published MD5

Run it credential-free before fetching (records expectations, gates read
ABSENT) and again after fetching (gates flip to PASS/FAIL). Machine-generated,
never hand-assembled; writes <benchmark>/reports/RUN_MANIFEST.json.

Usage:
    uv run python scripts/run_manifest.py benchmarks/sierra-madre-t99/aoi.yaml \\
        --tier provisional --track 99 --frame 75 --direction DESCENDING \\
        --start 2026-06-17 --end 2026-08-11 \\
        --cache-dir data/scratch/granules \\
        --out benchmarks/sierra-madre-t99/reports/RUN_MANIFEST.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.parse
from datetime import UTC, date, datetime
from pathlib import Path

import requests
from understory_core.aoi import AreaOfInterest
from understory_core.discovery import (
    GUNW_COLLECTIONS,
    GunwPair,
    dedupe_pairs,
    group_by_frame,
    longest_run,
    search_gunw_pairs,
    single_cycle_pairs,
)
from understory_core.ingest import HDF5_SIGNATURE
from understory_core.manifest import IngestManifest

CMR_GRANULES = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
MANIFEST_SCHEMA_VERSION = "1"


def cmr_published_record(granule_id: str, tier: str) -> dict:
    """The archive's own record for one granule, via an anonymous CMR query.

    Deliberately independent of asf_search's property plumbing: this is the
    second source the on-disk bytes are audited against, and the query string
    itself is recorded so anyone can replay it.
    """
    query = urllib.parse.urlencode(
        {
            "short_name": GUNW_COLLECTIONS[tier],
            "readable_granule_name": granule_id,
            "page_size": "2",
        }
    )
    url = f"{CMR_GRANULES}?{query}"
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    document = response.json()
    record: dict = {"cmr_query": url, "cmr_hits": document.get("hits", 0)}
    items = document.get("items", [])
    if not items:
        return record
    umm = items[0]["umm"]
    h5_name = f"{granule_id}.h5"
    for entry in umm.get("DataGranule", {}).get("ArchiveAndDistributionInformation", []):
        if entry.get("Name") != h5_name:
            continue
        checksum = entry.get("Checksum") or {}
        record["published_size_bytes"] = entry.get("SizeInBytes")
        record["published_checksum"] = checksum.get("Value")
        record["published_checksum_algorithm"] = checksum.get("Algorithm")
    for related in umm.get("RelatedUrls", []):
        if related.get("Type") == "GET DATA" and str(related.get("URL", "")).endswith(".h5"):
            record["download_url"] = related["URL"]
    return record


def local_gates(path: Path, published_size: int | None, published_md5: str | None) -> dict:
    """The three ingest gates against one on-disk file."""
    if not path.exists():
        return {"present": False, "hdf5_magic": "ABSENT", "size": "ABSENT", "md5": "ABSENT"}
    with open(path, "rb") as handle:
        magic_ok = handle.read(len(HDF5_SIGNATURE)) == HDF5_SIGNATURE
    size = path.stat().st_size
    digest = hashlib.md5()  # noqa: S324 — integrity vs the archive, not a security boundary
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    md5 = digest.hexdigest()
    return {
        "present": True,
        "hdf5_magic": "PASS" if magic_ok else "FAIL",
        "size": (
            "UNKNOWN" if published_size is None else ("PASS" if size == published_size else "FAIL")
        ),
        "size_bytes": size,
        "md5": (
            "UNKNOWN" if published_md5 is None else ("PASS" if md5 == published_md5 else "FAIL")
        ),
        "md5_local": md5,
    }


def build_manifest(
    aoi: AreaOfInterest,
    pairs: list[GunwPair],
    *,
    tier: str,
    start: date,
    end: date,
    cache_dir: Path,
) -> dict:
    ingest_manifest = IngestManifest.for_cache(cache_dir)
    discovery_query = {
        "endpoint": "asf_search.search -> CMR",
        "shortName": GUNW_COLLECTIONS[tier],
        "intersectsWith": aoi.wkt,
        "start": start.isoformat(),
        "end": end.isoformat(),
    }
    granules = []
    all_pass = True
    for pair in pairs:
        published = cmr_published_record(pair.granule_id, tier)
        cached = cache_dir / f"{pair.granule_id}.h5"
        gates = local_gates(
            cached,
            published.get("published_size_bytes"),
            published.get("published_checksum"),
        )
        row = ingest_manifest.get(pair.granule_id)
        verdict = (
            "PASS"
            if gates["present"]
            and gates["hdf5_magic"] == "PASS"
            and gates["size"] == "PASS"
            and gates["md5"] == "PASS"
            else ("ABSENT" if not gates["present"] else "FAIL")
        )
        all_pass = all_pass and verdict == "PASS"
        granules.append(
            {
                "granule_id": pair.granule_id,
                "reference_start": pair.reference_start.isoformat(),
                "secondary_start": pair.secondary_start.isoformat(),
                "temporal_baseline_days": pair.temporal_baseline_days,
                **published,
                "asf_reported_size_bytes": pair.size_bytes,
                "asf_reported_md5": pair.md5,
                "local_path": str(cached),
                "gates": gates,
                "ingest_manifest_row": None
                if row is None
                else {
                    "size_bytes": row.size_bytes,
                    "md5": row.md5,
                    "checksum_verified": row.checksum_verified,
                    "completed_at": row.completed_at.isoformat(),
                },
                "gate_verdict": verdict,
            }
        )
    first, last = pairs[0], pairs[-1]
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "aoi": aoi.name,
        "tier": tier,
        "track": first.track,
        "frame": first.frame,
        "direction": first.flight_direction,
        "pair_count": len(pairs),
        "series": f"{first.reference_start.date()} .. {last.secondary_start.date()}",
        "discovery_query": discovery_query,
        "granules": granules,
        "all_gates_pass": all_pass,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("aoi", type=Path)
    parser.add_argument("--tier", default="provisional", choices=sorted(GUNW_COLLECTIONS))
    parser.add_argument("--track", type=int, required=True)
    parser.add_argument("--frame", type=int, required=True)
    parser.add_argument("--direction", choices=("ASCENDING", "DESCENDING"), required=True)
    parser.add_argument("--start", required=True, help="ISO start date")
    parser.add_argument("--end", required=True, help="ISO end date")
    parser.add_argument("--cache-dir", type=Path, default=Path("data/scratch/granules"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    aoi = AreaOfInterest.from_yaml(args.aoi)
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    pairs = search_gunw_pairs(aoi, start=start, end=end, tier=args.tier)
    grouped = group_by_frame(dedupe_pairs(single_cycle_pairs(pairs)))
    key = (args.track, args.frame, args.direction)
    if key not in grouped:
        raise SystemExit(f"no 12-day series for {key}; available: {sorted(grouped)}")
    series = longest_run(grouped[key])

    manifest = build_manifest(
        aoi, series, tier=args.tier, start=start, end=end, cache_dir=args.cache_dir
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2) + "\n")
    for granule in manifest["granules"]:
        print(f"{granule['gate_verdict']:6s} {granule['granule_id']}")
    print(f"wrote {args.out} ({manifest['pair_count']} granules)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

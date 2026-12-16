"""Download OPERA DIST-ALERT status and date layers for an AOI and period.

Run this locally with NASA Earthdata credentials in ~/.netrc
(docs/DATA_ACCESS.md). It fetches only the two layers the harness reads
(STATUS and DATE), only the newest granule per MGRS tile in the period (the
layers are cumulative), and verifies every transfer through the same resilient
downloader used for NISAR granules.

    uv run python scripts/fetch_opera_dist.py \\
        --aoi benchmarks/sierra-madre-t99/aoi.yaml \\
        --product S1 --start 2026-06-01 --end 2026-08-31 \\
        --out benchmarks/sierra-madre-t99/data/dist-s1

Then point a benchmark at it with ``detector: reference-replay`` and
``granule_dir: data/dist-s1`` (S1), or turn HLS alerts into label records with
``scripts/import_opera_labels.py``.

If the catalog returns nothing for the default short name, the script searches
collections by keyword and prints the names the catalog does use; pass the
right one with ``--short-name``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests
from understory_core.aoi import AreaOfInterest
from understory_core.download import download_file
from understory_core.opera_dist import (
    CMR_COLLECTIONS_URL,
    CMR_GRANULES_URL,
    CMR_SHORT_NAMES,
    latest_per_tile,
)


def search(short_name: str, bbox: tuple[float, ...], start: str, end: str) -> list[dict]:
    entries: list[dict] = []
    page = 1
    while True:
        response = requests.get(
            CMR_GRANULES_URL,
            params={
                "short_name": short_name,
                "bounding_box": ",".join(f"{v:.6f}" for v in bbox),
                "temporal": f"{start}T00:00:00Z,{end}T23:59:59Z",
                "page_size": 2000,
                "page_num": page,
            },
            timeout=60,
        )
        response.raise_for_status()
        batch = response.json()["feed"]["entry"]
        entries += batch
        if len(batch) < 2000:
            return entries
        page += 1


def suggest_collections(product: str) -> list[str]:
    response = requests.get(
        CMR_COLLECTIONS_URL,
        params={"keyword": f"DIST-ALERT-{product}", "page_size": 50},
        timeout=60,
    )
    response.raise_for_status()
    return sorted({e.get("short_name", "?") for e in response.json()["feed"]["entry"]})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--aoi", type=Path, required=True)
    parser.add_argument("--product", choices=["S1", "HLS"], required=True)
    parser.add_argument("--start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--short-name", help="override the CMR collection short name")
    args = parser.parse_args(argv)

    aoi = AreaOfInterest.from_yaml(args.aoi)
    short_name = args.short_name or CMR_SHORT_NAMES[args.product]
    entries = search(short_name, aoi.shape.bounds, args.start, args.end)
    if not entries:
        names = suggest_collections(args.product)
        print(
            f"no granules for {short_name} in {args.start}..{args.end} over {aoi.name}. "
            f"Collections matching DIST-ALERT-{args.product}: {', '.join(names) or 'none'}",
            file=sys.stderr,
        )
        return 1

    picked = latest_per_tile(entries, args.product)
    print(f"{len(entries)} catalog entries -> newest of {len(picked)} tile(s)")
    args.out.mkdir(parents=True, exist_ok=True)
    session = requests.Session()  # ~/.netrc supplies Earthdata credentials
    for name, urls in picked:
        for url in urls.values():
            target = args.out / url.rsplit("/", 1)[-1]
            result = download_file(url, target, session=session)
            print(
                f"  {name.tile} {name.acquired:%Y-%m-%d} {target.name} ({result.size_bytes} bytes)"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())

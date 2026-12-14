"""Gate 3: is anything actually happening in an AOI's window? Credential-free reference check.

Two public references, neither needing an Earthdata login:

1. OPERA DIST-ALERT-HLS browse PNGs (public bucket). For each MGRS tile touching the AOI,
   compare the first and last browse image in the window and count flagged pixels.
   The georeferenced status GeoTIFFs are Earthdata-protected; the browse palette is not
   documented in the product spec, so counts are reported per browse colour, not per
   status class. Grey pixels persist across the window (likely finished disturbances
   carried over); the coloured ones are what changes. Treat this as a "not quiet" signal,
   not as labels.
2. Hansen GFC v1.13 annual forest loss (Google Cloud public bucket), summed over the AOI
   bounding box for pixels with >=30% tree cover in 2000. Annual, so it lags: it shows
   recent activity, not events inside a 2026 window. Loss includes fire.

Usage:
    uv run --with pillow --with rasterio --with numpy --with pyyaml \\
        python scripts/gate3_reference_check.py benchmarks/sierra-madre-t99/aoi.yaml \\
        --start 2026-06-01 --end 2026-08-31 --out reports/gate3-sierra-madre-t99.json
"""

from __future__ import annotations

import argparse
import collections
import io
import json
import math
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
import yaml
from PIL import Image
from rasterio.windows import from_bounds

CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
DIST = "OPERA_L3_DIST-ALERT-HLS_V1"
HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13"
BACKGROUND = (18, 18, 18)
GREY = {(119, 119, 119), (221, 221, 221)}
TREE_COVER_MIN = 30


def bbox(aoi_path: Path) -> tuple[float, float, float, float]:
    ring = yaml.safe_load(aoi_path.read_text())["geometry"]["coordinates"][0]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=300) as r:
        return r.read()


def dist_alert(b: tuple[float, ...], start: str, end: str) -> dict:
    q = (
        f"{CMR}?short_name={DIST}&bounding_box={','.join(map(str, b))}"
        f"&temporal={start}T00:00:00Z,{end}T23:59:59Z&page_size=2000"
    )
    entries = json.loads(fetch(q))["feed"]["entry"]
    tiles: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for e in entries:
        png = [
            ln["href"]
            for ln in e["links"]
            if ln["href"].startswith("https") and ln["href"].endswith("VEG-DIST-STATUS.png")
        ]
        if png:
            tiles[e["title"].split("_")[3]].append((e["time_start"][:10], png[0]))
    out = {"granules": len(entries), "tiles": {}}
    for tile, items in sorted(tiles.items()):
        items.sort()
        row = {}
        for tag, (date, url) in (("first", items[0]), ("last", items[-1])):
            px = np.asarray(Image.open(io.BytesIO(fetch(url))).convert("RGB")).reshape(-1, 3)
            counts = collections.Counter(tuple(int(v) for v in p) for p in px)
            row[tag] = {
                "date": date,
                "flagged_px": sum(v for k, v in counts.items() if k != BACKGROUND),
                "coloured_px": sum(
                    v for k, v in counts.items() if k != BACKGROUND and k not in GREY
                ),
                "by_colour": {f"{k[0]},{k[1]},{k[2]}": v for k, v in counts.items()},
            }
        out["tiles"][tile] = row
    return out


def hansen(b: tuple[float, ...], workdir: Path) -> dict:
    lat0 = math.ceil(b[3] / 10) * 10
    lon0 = math.floor(b[0] / 10) * 10
    tile = f"{lat0}{'N' if lat0 >= 0 else 'S'}_{abs(lon0):03d}{'W' if lon0 < 0 else 'E'}"
    if b[1] < lat0 - 10 or b[2] > lon0 + 10:
        raise SystemExit("AOI spans more than one Hansen tile; extend this script first")
    paths = {}
    for layer in ("lossyear", "treecover2000"):
        p = workdir / f"hansen_{layer}_{tile}.tif"
        if not p.exists():
            p.write_bytes(fetch(f"{HANSEN}/Hansen_GFC-2025-v1.13_{layer}_{tile}.tif"))
        paths[layer] = p
    with rasterio.open(paths["lossyear"]) as ly, rasterio.open(paths["treecover2000"]) as tc:
        w = from_bounds(*b, ly.transform)
        loss, cover = ly.read(1, window=w), tc.read(1, window=w)
        res = ly.res[0]
    lat = (b[1] + b[3]) / 2
    px_ha = res * 111320 * math.cos(math.radians(lat)) * res * 110574 / 1e4
    forest = cover >= TREE_COVER_MIN
    return {
        "tile": tile,
        "forest_2000_ha": round(float(forest.sum()) * px_ha),
        "loss_ha_by_year": {
            str(2000 + y): round(float(((loss == y) & forest).sum()) * px_ha) for y in range(1, 26)
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("aoi", type=Path)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cache", type=Path, default=Path("data/scratch"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    b = bbox(a.aoi)
    report = {
        "aoi": str(a.aoi),
        "bbox": b,
        "window": [a.start, a.end],
        "dist_alert": dist_alert(b, a.start, a.end),
        "hansen": hansen(b, a.cache),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=2))
    d = report["dist_alert"]["tiles"]
    first = sum(t["first"]["coloured_px"] for t in d.values())
    last = sum(t["last"]["coloured_px"] for t in d.values())
    print(f"DIST-ALERT: {report['dist_alert']['granules']} granules, {len(d)} tiles")
    for k, t in d.items():
        print(f"  {k}: coloured {t['first']['coloured_px']:>6} -> {t['last']['coloured_px']:>6}")
    print(f"  total coloured px {first} ({a.start}) -> {last} ({a.end})")
    h = report["hansen"]
    print(f"Hansen {h['tile']}: forest(>= {TREE_COVER_MIN}% cover, 2000) {h['forest_2000_ha']} ha")
    for y, v in list(h["loss_ha_by_year"].items())[-6:]:
        print(f"  {y}: {v} ha lost")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

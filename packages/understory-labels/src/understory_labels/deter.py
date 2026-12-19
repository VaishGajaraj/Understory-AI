"""Import INPE DETER polygons into the disturbance-event schema.

DETER (*Detecção de Desmatamento em Tempo Real*) is INPE's near-real-time
alert system for the Brazilian Amazon. It qualifies as an external
institutional record under `CONTRIBUTING.md`'s evidence standard, which names
it explicitly, so a DETER polygon supports `confirmed` without anyone here
curating a test set. That independence is the point: the label library cannot
be accused of grading its own homework.

Three properties of DETER decide how the conversion has to work.

**It is optical.** DETER runs on CBERS/Amazonia-1 style imagery and cannot see
under closed canopy, which is the exact gap Understory exists to measure. So
DETER-derived labels bound recall from below and nothing more. Scoring against
them answers "does coherence catch what optical already caught, and how much
earlier", and it structurally cannot answer "does coherence catch what optical
missed" — the events optical missed are, by construction, absent from the
label set. Any headline recall number carrying DETER labels must say so. The
converse is what makes it worth doing anyway: every DETER polygon carries a
detection date, so `optical_alert_date` is populated for free and the
lead-over-optical metric becomes measurable on real data.

**Its date is a detection date, not an event date.** `view_date` is when a
usable cloud-free scene revealed the disturbance, which is at or after the
disturbance itself and can lag it badly in the wet season. The honest encoding
is a window opening `lookback_days` before the view date and closing on it,
never a point date.

**It is CC-BY-SA 4.0**, while this library's data is CC-BY 4.0. Derived label
files therefore cannot be vendored into `data/events/` without relicensing the
collection, so the importer refuses to write there by default and stamps
provenance into every record.

    understory-labels-import-deter deter_public.geojson \\
        --aoi ../../benchmarks/amazon-para/aoi.yaml \\
        --out data/derived/amazon-para-deter.geojson \\
        --release "DETER-Amz 2026-07"
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import unicodedata
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry

from understory_labels import SCHEMA_VERSION
from understory_labels.geometry import area_ha as polygon_area_ha
from understory_labels.geometry import polygon_parts

logger = logging.getLogger(__name__)

# DETER's own class vocabulary, mapped to ours. DETER separates degradation
# from clear-cut and both from mining, which is precisely the axis the
# benchmark cares about: degradation and selective cutting are the
# under-canopy cases optical struggles with, and the cases L-band coherence is
# supposed to win. Keys are matched case-insensitively after stripping accents
# and collapsing separators, because the field arrives spelled several ways
# across DETER releases and export formats.
DETER_CLASS_MAP: dict[str, str] = {
    "degradacao": "selective-logging",
    "cs_desordenado": "selective-logging",
    "cs_geometrico": "selective-logging",
    "corte_seletivo": "selective-logging",
    "desmatamento_cr": "clearing",
    "desmatamento_veg": "clearing",
    "desmatamento_com_solo_exposto": "clearing",
    "mineracao": "mining",
    "cicatriz_de_queimada": "other",
    "aviso": "other",
}

# Candidate property names for each field we need. DETER exports vary between
# the shapefile (10-character DBF column names), the WFS GeoJSON, and the
# TerraBrasilis bulk download, so every field is looked up by alias list.
_CLASS_KEYS = ("classname", "class_name", "classe", "CLASSNAME", "CLASS_NAME")
_DATE_KEYS = ("view_date", "viewdate", "date", "data", "VIEW_DATE", "DATE")
# Polygon area in km². Not "areauckm": that is the part inside a conservation unit.
_AREA_KEYS = ("areamunkm", "area_km", "areakm", "AREAMUNKM")
_ID_KEYS = ("id", "gid", "fid", "objectid", "ID", "GID")

# DETER's revisit under partial cloud. The disturbance is known to have
# happened in the window ending at view_date; this is how far back it opens.
DEFAULT_LOOKBACK_DAYS = 15

# Below this, a polygon is smaller than a few 20 m coherence pixels and cannot
# be scored against a 20 m stack — see the minimum-detectable-size spec.
DEFAULT_MIN_AREA_HA = 0.5


def _is_cc_by_collection_dir(path: Path) -> bool:
    """True when path lands inside this library's CC-BY 4.0 event collection."""
    parts = path.resolve().parts
    return "understory-labels" in parts and "events" in parts


def _normalize_key(value: str) -> str:
    """Fold a DETER class string to a lookup key.

    Handles the accent and separator drift between releases: 'DEGRADAÇÃO',
    'Degradacao', 'CS_DESORDENADO', 'cs desordenado' all land on one key.
    """
    # Decompose, then drop the combining marks: this folds precomposed and
    # decomposed (NFD, common in DBF exports) accents alike.
    decomposed = unicodedata.normalize("NFD", value.strip().lower())
    folded = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    for separator in (" ", "-", "/"):
        folded = folded.replace(separator, "_")
    while "__" in folded:
        folded = folded.replace("__", "_")
    return folded


def _first_present(properties: dict, keys: Iterable[str]) -> Any:
    for key in keys:
        if key in properties and properties[key] not in (None, ""):
            return properties[key]
    return None


def _parse_view_date(raw: Any) -> date:
    """DETER dates arrive as 'YYYY-MM-DD', sometimes with a time component."""
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    text = str(raw).strip().replace("/", "-")
    for candidate in (text, text[:10]):
        try:
            return date.fromisoformat(candidate)
        except ValueError:
            continue
    raise ValueError(f"unparseable DETER view_date {raw!r}")


def _slugify_id(aoi_name: str, index: int, native_id: Any) -> str:
    native = _normalize_key(str(native_id)) if native_id is not None else ""
    native = "".join(ch for ch in native if ch.isalnum() or ch == "-")
    suffix = native or f"{index:04d}"
    slug = f"{_normalize_key(aoi_name).replace('_', '-')}-deter-{suffix}"
    return slug.strip("-")


def convert_feature(
    feature: dict,
    *,
    aoi_name: str,
    biome: str,
    release: str,
    index: int,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    status: str = "confirmed",
) -> dict:
    """Convert one DETER feature to a schema-valid disturbance-event feature."""
    properties = dict(feature.get("properties") or {})

    raw_class = _first_present(properties, _CLASS_KEYS)
    if raw_class is None:
        raise ValueError(f"DETER feature {index} has no recognizable class field")
    class_key = _normalize_key(str(raw_class))
    event_class = DETER_CLASS_MAP.get(class_key)
    if event_class is None:
        # Unmapped classes become 'other' rather than being dropped: a silently
        # discarded polygon is a silently missing label, which inflates
        # precision by removing true positives from the scoring set.
        logger.warning(
            "unmapped DETER class %r on feature %d — importing as 'other'; add it "
            "to DETER_CLASS_MAP if it should be scored differently",
            raw_class,
            index,
        )
        event_class = "other"

    raw_date = _first_present(properties, _DATE_KEYS)
    if raw_date is None:
        raise ValueError(f"DETER feature {index} has no view_date")
    view_date = _parse_view_date(raw_date)

    area_km2 = _first_present(properties, _AREA_KEYS)
    hectares: float | None = None
    if area_km2 is not None:
        try:
            hectares = round(float(area_km2) * 100.0, 4)
        except (TypeError, ValueError):
            hectares = None
    if hectares is None:
        # No usable area field: measure the polygon itself, when there is one.
        raw_geometry = feature.get("geometry")
        polygon = polygon_parts(shape(raw_geometry)) if raw_geometry else None
        hectares = round(polygon_area_ha(polygon), 4) if polygon is not None else None
    if not hectares or hectares <= 0:
        hectares = None

    return {
        "type": "Feature",
        "geometry": feature["geometry"],
        "properties": {
            "id": _slugify_id(aoi_name, index, _first_present(properties, _ID_KEYS)),
            "schema_version": SCHEMA_VERSION,
            "date_window": {
                "start": (view_date - timedelta(days=lookback_days)).isoformat(),
                "end": view_date.isoformat(),
            },
            "event_class": event_class,
            "status": status,
            "biome": biome,
            "evidence_source": (
                f"INPE DETER ({release}), class {raw_class}, view_date "
                f"{view_date.isoformat()}; CC-BY-SA 4.0"
            ),
            **({"area_ha": hectares} if hectares is not None else {}),
            # DETER *is* an optical alert system, so its detection date is the
            # optical baseline this project measures lead time against.
            "optical_alert_date": view_date.isoformat(),
            "notes": (
                "Imported from INPE DETER. date_window opens "
                f"{lookback_days} days before the DETER view date because "
                "view_date is a cloud-free-observation date, not an event date."
            ),
        },
    }


def convert_collection(
    features: list[dict],
    *,
    aoi_name: str,
    biome: str,
    release: str,
    clip: BaseGeometry | None = None,
    start: date | None = None,
    end: date | None = None,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    min_area_ha: float = DEFAULT_MIN_AREA_HA,
    status: str = "confirmed",
) -> tuple[list[dict], dict[str, int]]:
    """Convert and filter a DETER feature list. Returns (features, tally)."""
    tally = {
        "input": len(features),
        "dropped_outside_aoi": 0,
        "dropped_outside_window": 0,
        "dropped_too_small": 0,
        "kept": 0,
    }
    converted: list[dict] = []
    for index, feature in enumerate(features):
        if clip is not None:
            geometry = shape(feature["geometry"])
            if not geometry.intersects(clip):
                tally["dropped_outside_aoi"] += 1
                continue
            # Clip rather than keep whole: a polygon straddling the AOI edge
            # would otherwise credit the detector for area it never saw. A
            # polygon that only touches the edge clips to a line: no label.
            clipped = polygon_parts(geometry.intersection(clip))
            if clipped is None:
                tally["dropped_outside_aoi"] += 1
                continue
            # DETER's own area is for the whole polygon; use what lies inside.
            properties = {
                k: v for k, v in (feature.get("properties") or {}).items() if k not in _AREA_KEYS
            }
            clipped_ha = polygon_area_ha(clipped)
            # Checked here, before rounding can turn a sliver's area into nothing.
            if clipped_ha < min_area_ha:
                tally["dropped_too_small"] += 1
                continue
            properties["areamunkm"] = clipped_ha / 100.0
            feature = {**feature, "geometry": mapping(clipped), "properties": properties}

        record = convert_feature(
            feature,
            aoi_name=aoi_name,
            biome=biome,
            release=release,
            index=index,
            lookback_days=lookback_days,
            status=status,
        )
        window_end = date.fromisoformat(record["properties"]["date_window"]["end"])
        window_start = date.fromisoformat(record["properties"]["date_window"]["start"])
        # Overlap, not containment: an event whose window straddles the stack
        # boundary is still detectable inside it.
        if (start is not None and window_end < start) or (end is not None and window_start > end):
            tally["dropped_outside_window"] += 1
            continue
        area_ha = record["properties"].get("area_ha")
        if area_ha is not None and area_ha < min_area_ha:
            tally["dropped_too_small"] += 1
            continue
        converted.append(record)

    # Stable ids even when the source omits one: renumber positionally after
    # filtering so reruns of the same input produce the same file.
    seen: dict[str, int] = {}
    for record in converted:
        base = record["properties"]["id"]
        count = seen.get(base, 0)
        seen[base] = count + 1
        if count:
            record["properties"]["id"] = f"{base}-{count + 1}"

    tally["kept"] = len(converted)
    return converted, tally


def _load_features(path: Path) -> list[dict]:
    with open(path) as handle:
        payload = json.load(handle)
    if payload.get("type") == "FeatureCollection":
        return list(payload.get("features") or [])
    if payload.get("type") == "Feature":
        return [payload]
    raise ValueError(f"{path}: expected a GeoJSON Feature or FeatureCollection")


def _load_aoi(path: Path) -> tuple[str, str, BaseGeometry]:
    """Read an AOI yaml without importing understory_core.

    This package deliberately imports nothing internal (import-linter enforces
    it), so the three fields needed here are read directly.
    """
    import yaml

    with open(path) as handle:
        document = yaml.safe_load(handle)
    return (
        str(document["name"]),
        str(document.get("biome") or "unknown"),
        shape(document["geometry"]),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="understory-labels-import-deter",
        description=(
            "Convert INPE DETER polygons into disturbance-event labels. "
            "DETER is optical, so the result bounds recall from below and "
            "measures lead time over optical; it cannot measure detections "
            "optical missed."
        ),
    )
    parser.add_argument(
        "source", type=Path, help="DETER GeoJSON (WFS export or converted shapefile)"
    )
    parser.add_argument("--out", type=Path, required=True, help="Output GeoJSON path")
    parser.add_argument("--aoi", type=Path, help="AOI yaml to clip and name against")
    parser.add_argument("--aoi-name", default=None, help="Override the AOI slug used in event ids")
    parser.add_argument("--biome", default=None, help="Override the biome slug")
    parser.add_argument(
        "--release",
        required=True,
        help="DETER release identifier for evidence_source, e.g. 'DETER-Amz 2026-07'",
    )
    parser.add_argument("--start", default=None, help="Drop events whose window ends before this")
    parser.add_argument("--end", default=None, help="Drop events whose window starts after this")
    parser.add_argument("--lookback-days", type=int, default=DEFAULT_LOOKBACK_DAYS)
    parser.add_argument("--min-area-ha", type=float, default=DEFAULT_MIN_AREA_HA)
    parser.add_argument(
        "--status",
        default="confirmed",
        choices=("confirmed", "candidate"),
        help=(
            "DETER is an external institutional record, so 'confirmed' is "
            "allowed by the evidence standard. Use 'candidate' when the "
            "release is preliminary."
        ),
    )
    parser.add_argument("--allow-cc-by-dir", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if not args.allow_cc_by_dir and _is_cc_by_collection_dir(args.out):
        print(
            f"refusing to write {args.out}: DETER is CC-BY-SA 4.0 and this "
            "library's data/events collection is CC-BY 4.0, so vendoring "
            "derived labels there would silently relicense the collection. "
            "Write outside it (e.g. data/derived/) instead.",
            file=sys.stderr,
        )
        return 2

    aoi_name = args.aoi_name
    biome = args.biome
    clip: BaseGeometry | None = None
    if args.aoi:
        discovered_name, discovered_biome, clip = _load_aoi(args.aoi)
        aoi_name = aoi_name or discovered_name
        biome = biome or discovered_biome
    if not aoi_name:
        print("--aoi or --aoi-name is required", file=sys.stderr)
        return 2

    features, tally = convert_collection(
        _load_features(args.source),
        aoi_name=aoi_name,
        biome=biome or "unknown",
        release=args.release,
        clip=clip,
        start=date.fromisoformat(args.start) if args.start else None,
        end=date.fromisoformat(args.end) if args.end else None,
        lookback_days=args.lookback_days,
        min_area_ha=args.min_area_ha,
        status=args.status,
    )

    collection = {
        "type": "FeatureCollection",
        "description": (
            f"Disturbance events derived from INPE DETER ({args.release}) over "
            f"{aoi_name}. Source data CC-BY-SA 4.0 (INPE/TerraBrasilis); this "
            "derived collection inherits CC-BY-SA 4.0, not the label library's "
            "CC-BY 4.0. DETER is optical: these labels bound recall from below "
            "and support the lead-over-optical metric, and cannot measure "
            "under-canopy events optical never saw."
        ),
        "features": features,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(collection, indent=2) + "\n")

    print(
        f"{args.out}: kept {tally['kept']}/{tally['input']} DETER polygons "
        f"(outside AOI {tally['dropped_outside_aoi']}, outside window "
        f"{tally['dropped_outside_window']}, below {args.min_area_ha} ha "
        f"{tally['dropped_too_small']})"
    )
    if tally["kept"] == 0:
        print(
            "no events survived filtering — check the DETER release covers the "
            "AOI and date window before treating this as an empty label set",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

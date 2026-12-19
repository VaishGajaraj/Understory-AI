"""Validate label data files against the JSON Schema and model invariants.

Run by CI over every file in data/events/; also the contributor-facing check:

    uv run understory-labels-validate data/events/*.geojson
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import jsonschema

from understory_labels.events import load_collection

SCHEMA_PATH = Path(__file__).parents[2] / "schema" / "disturbance-event.schema.json"


def validate_file(path: Path, seen_ids: dict[str, Path] | None = None) -> list[str]:
    """Return a list of human-readable problems (empty = valid).

    ``seen_ids`` carries ids across files, so the same id in two collections
    is caught; pass the same dict for every file in one run.
    """
    problems: list[str] = []
    try:
        with open(path) as f:
            collection = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        return [f"{path}: cannot read: {e}"]
    if not isinstance(collection, dict):
        return [f"{path}: expected a GeoJSON FeatureCollection object"]
    schema = json.loads(SCHEMA_PATH.read_text())
    validator = jsonschema.Draft202012Validator(schema)

    ids = seen_ids if seen_ids is not None else {}
    features = collection.get("features", [])
    if not isinstance(features, list):
        return [f"{path}: features must be a list"]
    for i, feature in enumerate(features):
        if not isinstance(feature, dict):
            problems.append(f"{path}: feature[{i}]: not an object")
            continue
        props = feature.get("properties") or {}
        for error in validator.iter_errors(props):
            problems.append(f"{path}: feature[{i}]: {error.message}")
        event_id = props.get("id") if isinstance(props, dict) else None
        if isinstance(event_id, str) and event_id:
            if event_id in ids:
                where = "" if ids[event_id] == path else f" (also in {ids[event_id]})"
                problems.append(f"{path}: feature[{i}]: duplicate id '{event_id}'{where}")
            else:
                ids[event_id] = path

    if not problems:
        try:
            load_collection(path)
        except (ValueError, KeyError) as e:
            problems.append(f"{path}: {e}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="understory-labels-validate")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)

    all_problems: list[str] = []
    seen_ids: dict[str, Path] = {}
    for path in args.files:
        all_problems.extend(validate_file(path, seen_ids))

    for problem in all_problems:
        print(problem, file=sys.stderr)
    if not all_problems:
        print(f"ok: {len(args.files)} file(s) valid")
    return 1 if all_problems else 0


if __name__ == "__main__":
    sys.exit(main())

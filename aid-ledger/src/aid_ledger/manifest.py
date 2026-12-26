"""The raw-file manifest: every file in raw/ with its SHA-256, size, capture time and source.

Same habit as the Berkeley Protocol: a reader can check that the ledger was rebuilt
from exactly these bytes. Files fetched by `aid-ledger fetch` are logged with their URL
and UTC time; files dropped in by hand are listed as "manual" with their file time.
"""

from __future__ import annotations

import csv
import hashlib
from datetime import UTC, datetime
from pathlib import Path

FIELDS = ["path", "sha256", "bytes", "captured_utc", "source_url", "license"]
LOG_NAME = "fetch_log.csv"
MANIFEST_NAME = "MANIFEST.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def log_fetch(raw_dir: Path, path: Path, url: str, license_note: str) -> None:
    """Append one line to raw/fetch_log.csv when a file is downloaded."""
    log = raw_dir / LOG_NAME
    new = not log.exists()
    with log.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["path", "captured_utc", "source_url", "license"])
        w.writerow([str(path.relative_to(raw_dir)), _now(), url, license_note])


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_log(raw_dir: Path) -> dict[str, dict[str, str]]:
    log = raw_dir / LOG_NAME
    if not log.exists():
        return {}
    with log.open(newline="", encoding="utf-8") as fh:
        return {row["path"]: row for row in csv.DictReader(fh)}  # last fetch wins


def write_manifest(raw_dir: Path) -> list[dict[str, str]]:
    log = _read_log(raw_dir)
    rows = []
    for p in sorted(raw_dir.rglob("*")):
        if not p.is_file() or p.name in (LOG_NAME, MANIFEST_NAME) or p.name.startswith("."):
            continue
        rel = str(p.relative_to(raw_dir))
        entry = log.get(rel)
        mtime = datetime.fromtimestamp(p.stat().st_mtime, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append(
            {
                "path": rel,
                "sha256": sha256(p),
                "bytes": str(p.stat().st_size),
                "captured_utc": entry["captured_utc"] if entry else f"{mtime} (file time)",
                "source_url": entry["source_url"] if entry else "manual",
                "license": entry["license"] if entry else "",
            }
        )
    with (raw_dir / MANIFEST_NAME).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return rows


def verify_manifest(raw_dir: Path) -> list[str]:
    """Return a list of problems: missing files or changed hashes. Empty means it verifies."""
    path = raw_dir / MANIFEST_NAME
    if not path.exists():
        return [f"no {MANIFEST_NAME} in {raw_dir}"]
    problems = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            f = raw_dir / row["path"]
            if not f.exists():
                problems.append(f"missing: {row['path']}")
            elif sha256(f) != row["sha256"]:
                problems.append(f"changed: {row['path']}")
    return problems

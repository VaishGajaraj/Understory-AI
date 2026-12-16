"""understory-compare: run several benchmark configs and tabulate them side by side.

A comparison is only as honest as its inputs, so this module adds no numbers
of its own: every row is a full ``understory-bench`` run (report, Markdown
twin and alert layer are still written per config), and the table is lifted
from those machine-generated reports.

Usage:
    uv run understory-compare CONFIG [CONFIG ...] --out reports/comparison.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from understory_core.logutil import setup_logging

from understory_detect import kill_criteria
from understory_detect.cli import _atomic_write_text, run_benchmark

COLUMNS: list[tuple[str, str]] = [
    ("benchmark", "Benchmark"),
    ("detector", "Detector"),
    ("event_precision", "Precision"),
    ("event_recall", "Recall"),
    ("f1", "F1"),
    ("false_positives", "FP"),
    ("false_negatives", "FN"),
    ("median_detection_latency_days", "Latency (d)"),
    ("suppressed_passes", "Passes lost to scene guard"),
    ("verdict", "Kill criteria"),
]


def comparison_row(report: dict[str, Any]) -> dict[str, Any]:
    """One table row from one benchmark report."""
    diagnostics = report.get("diagnostics") or {}
    verdict = kill_criteria.KillCriteriaVerdict.model_validate(report["kill_criteria"])
    statuses = " / ".join(
        f"{c.name} {c.status}" + (f" (scaffold {c.scaffold_status})" if c.scaffold_status else "")
        for c in verdict.criteria
    )
    suppressed = diagnostics.get("suppressed_passes")
    return {
        "benchmark": report["benchmark"],
        "detector": f"{report['detector']} {report['detector_version']}",
        "event_precision": round(report["event_precision"], 3),
        "event_recall": round(report["event_recall"], 3),
        "f1": round(report["f1"], 3),
        "false_positives": report["false_positives"],
        "false_negatives": report["false_negatives"],
        "median_detection_latency_days": report["median_detection_latency_days"],
        "suppressed_passes": len(suppressed) if suppressed is not None else None,
        "verdict": statuses,
        "synthetic": verdict.synthetic,
    }


def render_table(rows: list[dict[str, Any]]) -> str:
    header = "| " + " | ".join(title for _, title in COLUMNS) + " |"
    rule = "|" + "|".join("---" for _ in COLUMNS) + "|"
    body = [
        "| " + " | ".join("—" if row[key] is None else str(row[key]) for key, _ in COLUMNS) + " |"
        for row in rows
    ]
    lines = [header, rule, *body]
    if any(row["synthetic"] for row in rows):
        lines += ["", "Synthetic rows are scaffolding, not claims."]
    return "\n".join(lines) + "\n"


def compare(configs: list[Path]) -> list[dict[str, Any]]:
    return [comparison_row(run_benchmark(path)) for path in configs]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="understory-compare",
        description="Run benchmark configs and write a side-by-side comparison.",
    )
    parser.add_argument("configs", type=Path, nargs="+", help="benchmark config files")
    parser.add_argument("--out", type=Path, required=True, help="comparison JSON path")
    parser.add_argument("-v", "--verbose", action="count", default=0)
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    try:
        rows = compare(args.configs)
    except FileNotFoundError as error:
        print(str(error), file=sys.stderr)
        return 2
    _atomic_write_text(args.out, json.dumps({"rows": rows}, indent=2) + "\n")
    table = render_table(rows)
    _atomic_write_text(args.out.with_suffix(".md"), table)
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())

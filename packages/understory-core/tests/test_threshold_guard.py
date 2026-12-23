"""Guard: every cut-off set at a false-alarm rate goes through ``understory_core.thresholds``.

Two older patterns each made a study run below its stated rate, because cells
tied at the cut-off were never flagged (see docs/VALIDATION.md, December 19,
2026). This test fails if either comes back:

- a cut-off taken as ``np.quantile(x, 1 - rate)`` outside ``thresholds.py``;
- a map drawn as ``score > threshold`` right after ``recall_at_rate``, which
  counts tied cells in the recall but leaves them off the map.

Cut-offs found by a search that keeps a grouped map at or under the rate
(patch filter, ring growth) use neither pattern and are allowed.
"""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "understory_core"
QUANTILE_AT_RATE = re.compile(r"np\.(nan)?quantile\([^)]*1\s*-\s*[A-Za-z_]*(RATE|rate)\b")
STRICT_AFTER_RECALL = re.compile(r">\s*threshold\b")


def _sources() -> list[Path]:
    return sorted(p for p in SRC.glob("*.py") if p.name != "thresholds.py")


def test_no_cut_off_is_a_plain_quantile_at_the_rate():
    hits = [
        f"{p.name}:{n}"
        for p in _sources()
        for n, line in enumerate(p.read_text().splitlines(), 1)
        if QUANTILE_AT_RATE.search(line)
    ]
    assert not hits, f"use thresholds.calibrate instead: {hits}"


def test_no_map_drops_the_tied_cells_that_its_recall_counts():
    hits = []
    for p in _sources():
        lines = p.read_text().splitlines()
        for n, line in enumerate(lines):
            if "recall_at_rate(" not in line or "def recall_at_rate" in line:
                continue
            for k, after in enumerate(lines[n + 1 : n + 4], n + 2):
                if STRICT_AFTER_RECALL.search(after) and "flag(" not in after:
                    hits.append(f"{p.name}:{k}")
    assert not hits, f"draw the map with thresholds.flag: {hits}"

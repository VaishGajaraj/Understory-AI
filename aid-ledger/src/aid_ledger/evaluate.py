"""Hand labels and THE NUMBER's first half: matcher precision and recall.

`sample` draws pairs to label, stratified by band so the uncertain middle is well
covered, and writes each pair's sampling weight. Precision and recall are then
estimated with those weights, so they describe all candidate pairs, not the sample.

Recall here is recall among candidate pairs that blocking produced. A true match that
blocking never proposed is invisible to it; the README says so.
"""

from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

from aid_ledger.match import PAIR_FIELDS, Pair, pair_row

LABEL_FIELDS = ["label", "note", "stratum", "sample_weight", *PAIR_FIELDS]
# Share of the sample per band. The review band is where the matcher is least sure.
STRATA = {"accept": 0.35, "review": 0.40, "reject": 0.25}
REJECT_FLOOR = 0.01  # ignore reject pairs below this; they are almost all obvious non-matches


def sample(pairs: list[Pair], n: int, path: Path, seed: int = 20261219) -> int:
    rng = random.Random(seed)
    pools: dict[str, list[Pair]] = defaultdict(list)
    for p in pairs:
        if p.band == "reject" and p.prob < REJECT_FLOOR:
            continue
        pools[p.band].append(p)
    rows = []
    for band, share in STRATA.items():
        pool = sorted(pools.get(band, []), key=lambda p: p.pair_id)
        k = min(len(pool), round(n * share))
        for p in rng.sample(pool, k):
            row = pair_row(p)
            row.update(label="", note="", stratum=band, sample_weight=f"{len(pool) / k:.4f}")
            rows.append(row)
    rows.sort(key=lambda r: (r["stratum"], r["pair_id"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LABEL_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def evaluate(path: Path) -> dict[str, float]:
    """Read a labelled file (label = match / no / unsure) and estimate precision and recall.

    A pair is predicted a match when its band is accept. Unsure and blank labels are skipped.
    """
    tp = fp = fn = 0.0
    counts = defaultdict(int)
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            label = row["label"].strip().lower()
            if label in ("y", "yes", "1", "true"):
                label = "match"
            if label in ("n", "0", "false", "no_match", "nonmatch"):
                label = "no"
            counts[label or "blank"] += 1
            if label not in ("match", "no"):
                continue
            w = float(row.get("sample_weight") or 1.0)
            predicted = row["band"] == "accept"
            if predicted and label == "match":
                tp += w
            elif predicted:
                fp += w
            elif label == "match":
                fn += w
    precision = tp / (tp + fp) if tp + fp else float("nan")
    recall = tp / (tp + fn) if tp + fn else float("nan")
    return {
        "precision": precision,
        "recall": recall,
        "labelled": counts["match"] + counts["no"],
        "unsure": counts["unsure"],
        "blank": counts["blank"],
    }

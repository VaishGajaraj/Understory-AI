"""Award matching across sources with no shared key: Fellegi-Sunter scoring over blocked pairs.

Each candidate pair is compared on four things (award id, partner, dollars, dates). Each
comparison lands on a level, and each level carries m = P(level | same award) and
u = P(level | different awards) from config. The pair's evidence is the sum of
log2(m/u); with the prior this gives a posterior match probability. Pairs are then
banded: accept, review (the uncertain middle that hand labels and, later, an LLM
adjudicator look at), or reject.

Records whose partner the government redacted are never matched: matching them would
reveal the withheld name through the other source.
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from pathlib import Path

from aid_ledger.ids import keys_close
from aid_ledger.names import block_key, similarity
from aid_ledger.records import SOURCES, Record

SIMILAR_NAME = 0.88
SAME_START_DAYS = 90


@dataclass
class MatchConfig:
    prior: float
    accept_at: float
    review_at: float
    fy_slack: int
    levels: dict[str, dict[str, tuple[float, float]]]

    @classmethod
    def from_toml(cls, cfg: dict) -> MatchConfig:
        m = cfg["match"]
        levels = {
            comp: {lvl: (float(v["m"]), float(v["u"])) for lvl, v in lv.items()}
            for comp, lv in m["levels"].items()
        }
        return cls(
            prior=float(m["prior_match_rate"]),
            accept_at=float(m["accept_at"]),
            review_at=float(m["review_at"]),
            fy_slack=int(m["fiscal_year_slack"]),
            levels=levels,
        )

    def weight(self, comparison: str, level: str) -> float:
        m, u = self.levels[comparison][level]
        return math.log2(m / u)


@dataclass
class Pair:
    left: Record
    right: Record
    levels: dict[str, str] = field(default_factory=dict)
    weight: float = 0.0
    prob: float = 0.0
    band: str = ""

    @property
    def pair_id(self) -> str:
        return (
            f"{self.left.source}:{self.left.record_id}~{self.right.source}:{self.right.record_id}"
        )


def compare(a: Record, b: Record) -> dict[str, str]:
    return {
        "award_id": _award_id_level(a, b),
        "partner": _partner_level(a, b),
        "amount": _amount_level(a.obligated, b.obligated),
        "dates": _date_level(a, b),
    }


def _award_id_level(a: Record, b: Record) -> str:
    ka, kb = a.all_keys, b.all_keys
    if ka & kb:
        return "exact"
    if any(keys_close(x, y) for x in ka for y in kb):
        return "close"
    return "none"


def _partner_level(a: Record, b: Record) -> str:
    if a.partner_uei and a.partner_uei == b.partner_uei:
        return "same"
    if a.partner and a.partner == b.partner:
        return "same"
    if similarity(a.partner, b.partner) >= SIMILAR_NAME:
        return "similar"
    return "different"


def _amount_level(x: float, y: float) -> str:
    if x <= 0 or y <= 0:
        return "missing"
    ratio = min(x, y) / max(x, y)
    if ratio >= 0.9:
        return "within_10pct"
    if ratio >= 0.5:
        return "within_50pct"
    return "far"


def _date_level(a: Record, b: Record) -> str:
    sa, sb = _d(a.start), _d(b.start)
    if sa and sb and abs((sa - sb).days) <= SAME_START_DAYS:
        return "same_start"
    if a.fy_first and b.fy_first and a.fy_first <= b.fy_last and b.fy_first <= a.fy_last:
        return "overlap"
    return "apart"


def _d(text: str) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def score(pair: Pair, cfg: MatchConfig) -> Pair:
    pair.levels = compare(pair.left, pair.right)
    pair.weight = sum(cfg.weight(c, lvl) for c, lvl in pair.levels.items())
    odds = cfg.prior / (1 - cfg.prior) * 2**pair.weight
    pair.prob = odds / (1 + odds)
    if pair.prob >= cfg.accept_at:
        pair.band = "accept"
    elif pair.prob >= cfg.review_at:
        pair.band = "review"
    else:
        pair.band = "reject"
    return pair


def candidates(left: list[Record], right: list[Record], fy_slack: int) -> Iterable[Pair]:
    """Blocked candidate pairs: a shared id key or id prefix, or same partner and nearby years."""
    by_key: dict[str, list[Record]] = defaultdict(list)
    by_prefix: dict[str, list[Record]] = defaultdict(list)
    by_partner: dict[str, list[Record]] = defaultdict(list)
    for r in right:
        if r.redacted:
            continue
        for k in r.all_keys:
            by_key[k].append(r)
            by_prefix[k[:6]].append(r)
        for b in {block_key(r.partner), r.partner_uei} - {""}:
            by_partner[b].append(r)
    for a in left:
        if a.redacted:
            continue
        seen: set[str] = set()
        pool: list[Record] = []
        for k in a.all_keys:
            pool += by_key.get(k, []) + by_prefix.get(k[:6], [])
        for b in {block_key(a.partner), a.partner_uei} - {""}:
            pool += [r for r in by_partner.get(b, []) if _years_near(a, r, fy_slack)]
        for r in pool:
            if r.record_id not in seen:
                seen.add(r.record_id)
                yield Pair(a, r)


def _years_near(a: Record, b: Record, slack: int) -> bool:
    if not a.fy_first or not b.fy_first:
        return True
    return a.fy_first - slack <= b.fy_last and b.fy_first - slack <= a.fy_last


def match_all(records: list[Record], cfg: MatchConfig) -> tuple[list[Pair], list[Pair]]:
    """Score every candidate pair across each pair of sources; return (all scored, accepted links).

    Links are one-to-one per source pair, best first, except that pairs sharing an
    award id exactly may be many-to-one (one award reported as several activities).
    """
    by_source: dict[str, list[Record]] = {s: [] for s in SOURCES}
    for r in records:
        by_source[r.source].append(r)
    scored: list[Pair] = []
    links: list[Pair] = []
    for s1, s2 in combinations(SOURCES, 2):
        pairs = [score(p, cfg) for p in candidates(by_source[s1], by_source[s2], cfg.fy_slack)]
        scored += pairs
        used_l: set[str] = set()
        used_r: set[str] = set()
        for p in sorted(pairs, key=lambda p: (-p.prob, p.pair_id)):
            if p.band != "accept":
                break
            exact = p.levels["award_id"] == "exact"
            if not exact and (p.left.record_id in used_l or p.right.record_id in used_r):
                continue
            links.append(p)
            used_l.add(p.left.record_id)
            used_r.add(p.right.record_id)
    return scored, links


PAIR_FIELDS = [
    "pair_id", "band", "prob", "weight", "lvl_award_id", "lvl_partner", "lvl_amount",
    "lvl_dates", "left_source", "left_record_id", "left_award_id", "left_partner",
    "left_obligated", "left_fy", "right_source", "right_record_id", "right_award_id",
    "right_partner", "right_obligated", "right_fy",
]  # fmt: skip


def write_pairs(pairs: list[Pair], path: Path, floor: float = 0.001) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PAIR_FIELDS)
        w.writeheader()
        for p in sorted(pairs, key=lambda p: (-p.prob, p.pair_id)):
            if p.prob < floor:
                continue
            w.writerow(pair_row(p))


def pair_row(p: Pair) -> dict[str, str]:
    row = {
        "pair_id": p.pair_id,
        "band": p.band,
        "prob": f"{p.prob:.4f}",
        "weight": f"{p.weight:.2f}",
    }
    for c in ("award_id", "partner", "amount", "dates"):
        row[f"lvl_{c}"] = p.levels.get(c, "")
    for side, r in (("left", p.left), ("right", p.right)):
        row[f"{side}_source"] = r.source
        row[f"{side}_record_id"] = r.record_id
        row[f"{side}_award_id"] = r.award_id_raw
        row[f"{side}_partner"] = r.partner_raw
        row[f"{side}_obligated"] = f"{r.obligated:.2f}"
        row[f"{side}_fy"] = f"{r.fy_first}-{r.fy_last}"
    return row

"""USAspending.gov prime award downloads (Custom Award Data, or the bulk download API).

Handles both file shapes USAspending produces: prime award *transactions* (one row
per action; summed per award here) and prime award *summaries* (one row per award).
Contracts and assistance use different id columns; both are read.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from aid_ledger.ids import award_key
from aid_ledger.names import PartnerResolver, is_redacted
from aid_ledger.records import Record, fiscal_year, parse_amount, parse_date
from aid_ledger.sources._io import files_in, has_any, iter_csv_rows, pick

AWARD_UID = ("contract_award_unique_key", "assistance_award_unique_key", "award_unique_key")
TXN_UID = ("contract_transaction_unique_key", "assistance_transaction_unique_key")
PIID = ("award_id_piid",)
FAIN = ("award_id_fain",)
URI = ("award_id_uri",)
PARENT = ("parent_award_id_piid", "parent_award_piid")
TXN_AMOUNT = ("federal_action_obligation",)
AWARD_AMOUNT = ("total_obligated_amount", "total_dollars_obligated", "award_amount")
COUNTRY = (
    "primary_place_of_performance_country_code",
    "prime_award_summary_place_of_performance_country_code",
)
COUNTRY_NAME = ("primary_place_of_performance_country_name",)


class SchemaError(ValueError):
    pass


def load(raw_dir: Path, resolver: PartnerResolver, iso3: str, data_root: Path) -> list[Record]:
    """Read every USAspending CSV or zip under raw_dir and return one Record per award."""
    by_award: dict[str, dict] = {}
    txn_sum: dict[str, float] = defaultdict(float)
    seen_txn: set[str] = set()
    for path in files_in(raw_dir, ".csv", ".zip"):
        rel = str(path.relative_to(data_root))
        for _member, row in iter_csv_rows(path):
            if not has_any(row, *AWARD_UID):
                raise SchemaError(
                    f"{path.name}: no award unique key column. Columns seen: {sorted(row)[:40]}"
                )
            uid = pick(row, *AWARD_UID)
            if not uid:
                continue
            if not _in_country(row, iso3):
                continue
            txn = pick(row, *TXN_UID)
            if txn:
                if txn in seen_txn:  # the same file pulled twice
                    continue
                seen_txn.add(txn)
                txn_sum[uid] += parse_amount(pick(row, *TXN_AMOUNT))
            a = by_award.setdefault(uid, {"rows": 0, "dates": [], "file": rel, "summary": None})
            a["rows"] += 1
            d = parse_date(pick(row, "action_date"))
            if d:
                a["dates"].append(d)
            if not txn:
                a["summary"] = parse_amount(pick(row, *AWARD_AMOUNT))
            # Later rows carry the latest recipient name and dates; keep the last one seen.
            a["row"] = row
    return [_to_record(uid, a, txn_sum.get(uid), resolver) for uid, a in by_award.items()]


def _in_country(row: dict[str, str], iso3: str) -> bool:
    code = pick(row, *COUNTRY).upper()
    if code:
        return code == iso3.upper()
    # Files filtered at download time may omit the column; keep them.
    name = pick(row, *COUNTRY_NAME)
    return not name or name.strip().upper() == "SUDAN"


def _to_record(uid: str, a: dict, txn_total: float | None, resolver: PartnerResolver) -> Record:
    row = a["row"]
    piid, fain, uri = pick(row, *PIID), pick(row, *FAIN), pick(row, *URI)
    raw_id = piid or fain or uri
    alt = {award_key(x) for x in (pick(row, *PARENT), uri if raw_id != uri else "")} - {""}
    partner_raw = pick(row, "recipient_name", "recipient_name_raw")
    start = parse_date(pick(row, "period_of_performance_start_date"))
    end = parse_date(
        pick(row, "period_of_performance_current_end_date", "period_of_performance_end_date")
    )
    dates = a["dates"] or [d for d in (start,) if d]
    fys = [fiscal_year(d) for d in dates] or [0]
    obligated = txn_total if txn_total is not None else (a["summary"] or 0.0)
    redacted = is_redacted(partner_raw)
    return Record(
        source="usaspending",
        record_id=uid,
        award_id_raw=raw_id,
        award_key=award_key(raw_id),
        alt_keys="|".join(sorted(alt)),
        agency=pick(row, "awarding_agency_name", "awarding_toptier_agency_name"),
        partner_raw="" if redacted else partner_raw,
        partner="" if redacted else resolver.canonical(partner_raw),
        partner_uei="" if redacted else pick(row, "recipient_uei"),
        redacted=redacted,
        title=pick(
            row,
            "prime_award_base_transaction_description",
            "transaction_description",
            "award_description",
        )[:200],
        start=start.isoformat() if start else "",
        end=end.isoformat() if end else "",
        fy_first=min(fys),
        fy_last=max(fys),
        obligated=round(obligated, 2),
        disbursed=0.0,
        n_transactions=a["rows"],
        raw_file=a["file"],
    )

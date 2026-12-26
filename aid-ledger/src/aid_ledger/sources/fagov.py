"""ForeignAssistance.gov complete dataset (live site or the community mirror).

The file is transaction-level (obligations and disbursements by fiscal year) for every
country; rows for the target country are summed per activity. The dataset stopped
updating after FY2024 data.
"""

from __future__ import annotations

from pathlib import Path

from aid_ledger.ids import award_key
from aid_ledger.names import PartnerResolver, is_redacted
from aid_ledger.records import Record, parse_amount, parse_date
from aid_ledger.sources._io import files_in, iter_csv_rows, pick

COUNTRY = ("Country Code", "country_code")
ACTIVITY_ID = ("Activity ID", "activity_id")
PROJECT_NO = ("Activity Project Number", "activity_project_number")
PARTNER = ("Implementing Partner Name", "implementing_partner_name")
AGENCY = ("Managing Agency Name", "managing_agency_name")
TXN_TYPE = ("Transaction Type Name", "transaction_type_name")
FY = ("Fiscal Year", "fiscal_year")
AMOUNT = ("Current Dollar Amount", "Current Amount", "current_amount", "current_dollar_amount")


def load(raw_dir: Path, resolver: PartnerResolver, iso3: str, data_root: Path) -> list[Record]:
    acts: dict[str, dict] = {}
    for path in files_in(raw_dir, ".csv", ".zip"):
        rel = str(path.relative_to(data_root))
        skip: set[str] = set()
        for member, row in iter_csv_rows(path):
            if member in skip:
                continue
            if not any(c in row for c in ACTIVITY_ID):
                skip.add(member)  # a summary file (country, sector...) in the same zip
                continue
            if pick(row, *COUNTRY).upper() != iso3.upper():
                continue
            # Some activities are reported by several partners; keep them apart.
            partner_raw = pick(row, *PARTNER)
            act_id = pick(row, *ACTIVITY_ID)
            key = f"{act_id}::{partner_raw}"
            a = acts.setdefault(
                key, {"row": row, "file": rel, "obl": 0.0, "dis": 0.0, "fys": [], "n": 0}
            )
            a["n"] += 1
            kind = pick(row, *TXN_TYPE).lower()
            amount = parse_amount(pick(row, *AMOUNT))
            if "obligation" in kind:
                a["obl"] += amount
            elif "disbursement" in kind:
                a["dis"] += amount
            else:
                continue  # budget requests and appropriations are not award money
            fy = pick(row, *FY)
            if fy[:4].isdigit():
                a["fys"].append(int(fy[:4]))
    out = []
    for i, (key, a) in enumerate(sorted(acts.items())):
        if not a["fys"]:
            continue
        row = a["row"]
        partner_raw = pick(row, *PARTNER)
        redacted = is_redacted(partner_raw)
        project = pick(row, *PROJECT_NO)
        start = parse_date(pick(row, "Activity Start Date", "activity_start_date"))
        end = parse_date(pick(row, "Activity End Date", "activity_end_date"))
        out.append(
            Record(
                source="fagov",
                # A redacted partner's name never leaves this function, even as an id.
                record_id=key if not redacted else f"{key.split('::')[0]}::redacted-{i}",
                award_id_raw=project,
                award_key=award_key(project),
                alt_keys="",
                agency=pick(row, *AGENCY),
                partner_raw="" if redacted else partner_raw,
                partner="" if redacted else resolver.canonical(partner_raw),
                partner_uei="",
                redacted=redacted,
                title=pick(row, "Activity Name", "activity_name")[:200],
                start=start.isoformat() if start else "",
                end=end.isoformat() if end else "",
                fy_first=min(a["fys"]),
                fy_last=max(a["fys"]),
                obligated=round(a["obl"], 2),
                disbursed=round(a["dis"], 2),
                n_transactions=a["n"],
                raw_file=a["file"],
            )
        )
    return out

"""IATI activity XML (USAID's per-country files on the IATI Registry).

Uses only standard IATI 2.0x elements: iati-identifier, other-identifier,
participating-org (role 4 = implementing), recipient-country, activity-date,
transaction (type 2 = outgoing commitment, 3 = disbursement, 4 = expenditure).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from aid_ledger.ids import award_key
from aid_ledger.names import PartnerResolver, is_redacted
from aid_ledger.records import Record, fiscal_year, parse_amount, parse_date
from aid_ledger.sources._io import files_in

COMMITMENT = {"2", "C"}
DISBURSEMENT = {"3", "4", "D", "E"}


def load(raw_dir: Path, resolver: PartnerResolver, iso2: str, data_root: Path) -> list[Record]:
    out: list[Record] = []
    for path in files_in(raw_dir, ".xml"):
        rel = str(path.relative_to(data_root))
        for _event, el in ET.iterparse(path, events=("end",)):
            if el.tag != "iati-activity":
                continue
            rec = _activity(el, resolver, iso2, rel)
            if rec:
                out.append(rec)
            el.clear()
    return out


def _text(el: ET.Element | None) -> str:
    if el is None:
        return ""
    narrative = el.find("narrative")
    return ((narrative.text if narrative is not None else el.text) or "").strip()


def _attr(el: ET.Element | None, name: str) -> str:
    return el.get(name, "") if el is not None else ""


def _activity(el: ET.Element, resolver: PartnerResolver, iso2: str, rel: str) -> Record | None:
    countries = {c.get("code", "").upper() for c in el.findall("recipient-country")}
    tx_countries = {c.get("code", "").upper() for c in el.findall("transaction/recipient-country")}
    if iso2.upper() not in countries | tx_countries:
        return None
    ident = (el.findtext("iati-identifier") or "").strip()
    others = {award_key(o.get("ref", "")) for o in el.findall("other-identifier")} - {""}
    implementers = [p for p in el.findall("participating-org") if p.get("role") == "4"]
    partner_raw = _text(implementers[0]) if implementers else ""
    redacted = is_redacted(partner_raw)

    obligated = disbursed = 0.0
    fys: list[int] = []
    n = 0
    default_currency = el.get("default-currency", "USD")
    for tx in el.findall("transaction"):
        kind = _attr(tx.find("transaction-type"), "code")
        value = tx.find("value")
        amount = parse_amount(value.text or "" if value is not None else "")
        currency = (value.get("currency") if value is not None else None) or default_currency
        if currency.upper() != "USD":
            continue  # this ledger is dollars only; other currencies are not converted
        d = parse_date(_attr(tx.find("transaction-date"), "iso-date"))
        if kind in COMMITMENT:
            obligated += amount
        elif kind in DISBURSEMENT:
            disbursed += amount
        else:
            continue
        n += 1
        if d:
            fys.append(fiscal_year(d))
    if not n:
        return None
    dates = {d.get("type"): parse_date(d.get("iso-date", "")) for d in el.findall("activity-date")}
    start = dates.get("2") or dates.get("1")  # actual start, else planned start
    end = dates.get("4") or dates.get("3")
    key = award_key(ident)
    title = _text(el.find("title"))
    return Record(
        source="iati",
        record_id=ident,
        award_id_raw=ident,
        award_key=key,
        alt_keys="|".join(sorted(others - {key})),
        agency=_text(el.find("reporting-org")),
        partner_raw="" if redacted else partner_raw,
        partner="" if redacted else resolver.canonical(partner_raw),
        partner_uei="",
        redacted=redacted,
        title=title[:200],
        start=start.isoformat() if start else "",
        end=end.isoformat() if end else "",
        fy_first=min(fys) if fys else 0,
        fy_last=max(fys) if fys else 0,
        obligated=round(obligated, 2),
        disbursed=round(disbursed, 2),
        n_transactions=n,
        raw_file=rel,
    )

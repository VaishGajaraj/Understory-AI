"""Command line: `aid-ledger <step>`. Steps run in order; `all` runs build to ledger.

fetch      download the three sources into data/raw/ (or drop files there by hand)
manifest   hash every raw file into data/raw/MANIFEST.csv
verify     check the raw files still match the manifest
build      load raw files into data/derived/records.csv
profile    summarise each source into data/derived/profile.md
match      score candidate pairs into data/derived/pairs.csv
ledger     link matched records into data/derived/ledger.csv and reconciliation.md
sample     draw pairs to hand-label into labels/pairs_to_label.csv
evaluate   precision and recall from a labelled file
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

from aid_ledger import fetch as fetch_mod
from aid_ledger.evaluate import evaluate, sample
from aid_ledger.ledger import (
    build_ledger,
    reconciliation,
    write_ledger,
    write_partners,
    write_reconciliation,
)
from aid_ledger.manifest import verify_manifest, write_manifest
from aid_ledger.match import MatchConfig, match_all, write_pairs
from aid_ledger.names import PartnerResolver
from aid_ledger.profile import profile, write_profile
from aid_ledger.records import SOURCES, Record, read_records, write_records
from aid_ledger.sources import fagov, iati, usaspending

HERE = Path(__file__).resolve().parents[2]


def _cfg(path: Path) -> dict:
    with path.open("rb") as fh:
        return tomllib.load(fh)


def _resolver(args: argparse.Namespace) -> PartnerResolver:
    return PartnerResolver.from_csv(args.aliases) if args.aliases.exists() else PartnerResolver()


def cmd_fetch(args: argparse.Namespace, cfg: dict) -> int:
    raw = args.data_dir / "raw"
    failed = []
    for name in args.sources:
        print(f"fetching {name} ...", flush=True)
        try:
            out = fetch_mod.FETCHERS[name](cfg, raw)
            print(f"  saved {out}")
        except Exception as exc:  # report and carry on with the other sources
            failed.append(name)
            print(f"  failed: {exc}", file=sys.stderr)
            print(
                f"  You can download it by hand into {raw / name}/ and run `aid-ledger manifest`.",
                file=sys.stderr,
            )
    write_manifest(raw)
    return 1 if failed else 0


def cmd_manifest(args: argparse.Namespace, cfg: dict) -> int:
    rows = write_manifest(args.data_dir / "raw")
    print(f"{len(rows)} files hashed into {args.data_dir / 'raw' / 'MANIFEST.csv'}")
    return 0


def cmd_verify(args: argparse.Namespace, cfg: dict) -> int:
    problems = verify_manifest(args.data_dir / "raw")
    for p in problems:
        print(p, file=sys.stderr)
    print("manifest verifies" if not problems else f"{len(problems)} problems")
    return 1 if problems else 0


def load_all(args: argparse.Namespace, cfg: dict) -> list[Record]:
    raw, resolver, scope = args.data_dir / "raw", _resolver(args), cfg["scope"]
    records: list[Record] = []
    loaders = {
        "usaspending": lambda d: usaspending.load(d, resolver, scope["iso3"], args.data_dir),
        "fagov": lambda d: fagov.load(d, resolver, scope["iso3"], args.data_dir),
        "iati": lambda d: iati.load(d, resolver, scope["iso2"], args.data_dir),
    }
    for name in SOURCES:
        d = raw / name
        if not d.exists() or not any(d.iterdir()):
            print(f"  {name}: no raw files in {d}, skipped")
            continue
        got = loaders[name](d)
        lo, hi = scope["first_fiscal_year"], scope["last_fiscal_year"]
        got = [r for r in got if not r.fy_first or (r.fy_last >= lo and r.fy_first <= hi)]
        print(f"  {name}: {len(got):,} records")
        records += got
    return records


def _derived(args: argparse.Namespace) -> Path:
    return args.data_dir / "derived"


def cmd_build(args: argparse.Namespace, cfg: dict) -> int:
    records = load_all(args, cfg)
    write_records(records, _derived(args) / "records.csv")
    print(f"{len(records):,} records written to {_derived(args) / 'records.csv'}")
    return 0 if records else 1


def _records(args: argparse.Namespace) -> list[Record]:
    path = _derived(args) / "records.csv"
    if not path.exists():
        raise SystemExit(f"{path} not found: run `aid-ledger build` first")
    return read_records(path)


def cmd_profile(args: argparse.Namespace, cfg: dict) -> int:
    write_profile(profile(_records(args)), _derived(args) / "profile.md")
    print(f"wrote {_derived(args) / 'profile.md'}")
    return 0


def cmd_match(args: argparse.Namespace, cfg: dict) -> int:
    scored, links = match_all(_records(args), MatchConfig.from_toml(cfg))
    write_pairs(scored, _derived(args) / "pairs.csv")
    bands = {b: sum(p.band == b for p in scored) for b in ("accept", "review", "reject")}
    print(f"{len(scored):,} candidate pairs {bands}; {len(links):,} links")
    return 0


def cmd_ledger(args: argparse.Namespace, cfg: dict) -> int:
    records = _records(args)
    _, links = match_all(records, MatchConfig.from_toml(cfg))
    rows = build_ledger(records, links, cfg["ledger"]["amount_agreement_tolerance"])
    write_ledger(rows, _derived(args) / "ledger.csv")
    write_partners(records, _derived(args) / "partners.csv")
    write_reconciliation(reconciliation(rows, records), _derived(args) / "reconciliation.md")
    print(f"{len(rows):,} awards in {_derived(args) / 'ledger.csv'}; see reconciliation.md")
    return 0


def cmd_sample(args: argparse.Namespace, cfg: dict) -> int:
    scored, _ = match_all(_records(args), MatchConfig.from_toml(cfg))
    out = args.labels_dir / "pairs_to_label.csv"
    n = sample(scored, args.n, out)
    print(f"{n} pairs to label in {out}. Fill `label` with match, no or unsure.")
    return 0


def cmd_evaluate(args: argparse.Namespace, cfg: dict) -> int:
    path = args.file or args.labels_dir / "pairs_to_label.csv"
    res = evaluate(path)
    print(
        f"precision {res['precision']:.3f}  recall {res['recall']:.3f}  "
        f"({res['labelled']} labelled, {res['unsure']} unsure, {res['blank']} blank)"
    )
    return 0


def cmd_all(args: argparse.Namespace, cfg: dict) -> int:
    for step in (cmd_build, cmd_profile, cmd_match, cmd_ledger):
        if code := step(args, cfg):
            return code
    return 0


COMMANDS = {
    "fetch": cmd_fetch,
    "manifest": cmd_manifest,
    "verify": cmd_verify,
    "build": cmd_build,
    "profile": cmd_profile,
    "match": cmd_match,
    "ledger": cmd_ledger,
    "sample": cmd_sample,
    "evaluate": cmd_evaluate,
    "all": cmd_all,
}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="aid-ledger", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("command", choices=COMMANDS)
    ap.add_argument("--data-dir", type=Path, default=HERE / "data")
    ap.add_argument("--config", type=Path, default=HERE / "config" / "sudan.toml")
    ap.add_argument("--aliases", type=Path, default=HERE / "config" / "partner_aliases.csv")
    ap.add_argument("--labels-dir", type=Path, default=HERE / "labels")
    ap.add_argument(
        "--sources", nargs="+", choices=SOURCES, default=list(SOURCES), help="for fetch"
    )
    ap.add_argument("--n", type=int, default=200, help="for sample: pairs to draw")
    ap.add_argument("--file", type=Path, help="for evaluate: labelled CSV")
    args = ap.parse_args(argv)
    return COMMANDS[args.command](args, _cfg(args.config))


if __name__ == "__main__":
    raise SystemExit(main())

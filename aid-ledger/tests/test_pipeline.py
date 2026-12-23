import csv

from aid_ledger.cli import main
from aid_ledger.evaluate import evaluate
from aid_ledger.ledger import build_ledger, reconciliation
from aid_ledger.manifest import verify_manifest
from aid_ledger.match import MatchConfig, match_all
from aid_ledger.records import read_records


def _run(data_dir, *args):
    return main([*args, "--data-dir", str(data_dir), "--labels-dir", str(data_dir / "labels")])


def _built(data_dir):
    assert _run(data_dir, "build") == 0
    return read_records(data_dir / "derived" / "records.csv")


def test_records_round_trip(data_dir):
    recs = _built(data_dir)
    assert {r.source for r in recs} == {"usaspending", "fagov", "iati"}
    assert len(recs) == 11


def test_matching(data_dir, cfg):
    _, links = match_all(_built(data_dir), MatchConfig.from_toml(cfg))
    linked = {(p.left.source, p.left.award_key or p.left.partner, p.right.source) for p in links}
    assert ("usaspending", "72099919IO00001", "fagov") in linked
    assert ("usaspending", "72099919IO00001", "iati") in linked
    assert ("fagov", "72099919IO00001", "iati") in linked
    assert ("usaspending", "72099920C00002", "fagov") in linked
    assert ("usaspending", "72099921CA00003", "fagov") in linked  # no shared id
    # the older UNICEF award is a different award
    assert not any("72099917IO00009" in (p.left.award_key, p.right.award_key) for p in links)


def test_redacted_never_matched(data_dir, cfg):
    scored, _ = match_all(_built(data_dir), MatchConfig.from_toml(cfg))
    assert scored and not any(p.left.redacted or p.right.redacted for p in scored)


def test_ledger_and_reconciliation(data_dir, cfg):
    recs = _built(data_dir)
    _, links = match_all(recs, MatchConfig.from_toml(cfg))
    rows = build_ledger(recs, links, cfg["ledger"]["amount_agreement_tolerance"])
    by_key = {r.as_row()["award_key"]: r for r in rows}
    assert by_key["72099919IO00001"].agreement == "agree"
    assert len(by_key["72099919IO00001"].sources) == 3
    assert by_key["72099920C00002"].agreement == "disagree"  # $5M vs $3M
    assert by_key["72099926IO00005"].agreement == "single source"
    rec = reconciliation(rows, recs)
    us = rec["by_source"]["usaspending"]["all"]
    assert round(us["reconciled"]) == 12_000_000  # UNICEF 10M + Sahel 2M
    assert round(us["total"]) == 18_750_000


def test_cli_end_to_end_and_manifest(data_dir):
    assert _run(data_dir, "manifest") == 0
    assert verify_manifest(data_dir / "raw") == []
    assert _run(data_dir, "all") == 0
    for name in (
        "records.csv",
        "profile.md",
        "pairs.csv",
        "ledger.csv",
        "partners.csv",
        "reconciliation.md",
    ):
        assert (data_dir / "derived" / name).exists()
    text = (data_dir / "derived" / "ledger.csv").read_text()
    assert "Redacted" not in text.replace("REDACTED (withheld by source)", "")
    # a changed raw file is caught
    f = data_dir / "raw" / "fagov" / "us_foreign_aid_complete_sample.csv"
    f.write_text(f.read_text() + "\n")
    assert verify_manifest(data_dir / "raw") == [
        "changed: fagov/us_foreign_aid_complete_sample.csv"
    ]


def test_sample_and_evaluate(data_dir):
    _built(data_dir)
    assert _run(data_dir, "sample", "--n", "10") == 0
    path = data_dir / "labels" / "pairs_to_label.csv"
    rows = list(csv.DictReader(path.open()))
    assert rows and all(r["sample_weight"] for r in rows)
    for r in rows:  # label as the matcher predicted: perfect precision and recall
        r["label"] = "match" if r["band"] == "accept" else "no"
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    res = evaluate(path)
    assert res["precision"] == 1.0 and res["recall"] == 1.0

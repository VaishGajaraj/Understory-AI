from pathlib import Path

import pytest
from aid_ledger.names import PartnerResolver
from aid_ledger.sources import fagov, iati, usaspending


@pytest.fixture
def resolver(aliases: Path) -> PartnerResolver:
    return PartnerResolver.from_csv(aliases)


def test_usaspending_sums_transactions_drops_duplicates_and_other_countries(data_dir, resolver):
    recs = {
        r.award_key: r
        for r in usaspending.load(data_dir / "raw" / "usaspending", resolver, "SDN", data_dir)
    }
    assert "72066322CA00007" not in recs  # Ethiopia
    unicef = recs["72099919IO00001"]
    assert unicef.obligated == 10_000_000  # 5M + 5M, the repeated row is not counted
    assert (unicef.fy_first, unicef.fy_last) == (2019, 2020)
    assert recs["72099920C00002"].partner == "example development associates"


def test_usaspending_redacted_row_keeps_no_name(data_dir, resolver):
    recs = usaspending.load(data_dir / "raw" / "usaspending", resolver, "SDN", data_dir)
    red = [r for r in recs if r.redacted]
    assert len(red) == 1
    assert red[0].partner == red[0].partner_raw == red[0].partner_uei == ""


def test_usaspending_unknown_layout_fails_loudly(tmp_path, resolver):
    d = tmp_path / "raw" / "usaspending"
    d.mkdir(parents=True)
    (d / "odd.csv").write_text("id,amount\n1,2\n")
    with pytest.raises(usaspending.SchemaError):
        usaspending.load(d, resolver, "SDN", tmp_path)


def test_fagov_obligations_and_disbursements(data_dir, resolver):
    recs = fagov.load(data_dir / "raw" / "fagov", resolver, "SDN", data_dir)
    by_key = {r.award_key: r for r in recs if r.award_key}
    act1 = by_key["72099919IO00001"]
    assert act1.obligated == 10_000_000  # planned/appropriated rows are not award money
    assert act1.disbursed == 9_500_000
    assert by_key["72099920C00002"].award_id_raw == "720-999-20-C-00002"
    assert all(r.award_key != "72066322CA00007" for r in recs)


def test_fagov_redacted_name_not_in_record_id(data_dir, resolver):
    recs = fagov.load(data_dir / "raw" / "fagov", resolver, "SDN", data_dir)
    red = [r for r in recs if r.redacted]
    assert len(red) == 1 and "Redacted" not in red[0].record_id


def test_fagov_reads_inside_zip(tmp_path, data_dir, resolver):
    import zipfile

    d = tmp_path / "zipped"
    d.mkdir()
    with zipfile.ZipFile(d / "complete.zip", "w") as zf:
        zf.write(
            data_dir / "raw" / "fagov" / "us_foreign_aid_complete_sample.csv", "data/complete.csv"
        )
        zf.writestr("data/country_summary.csv", "Country Code,Total\nSDN,1\n")
    assert len(fagov.load(d, resolver, "SDN", tmp_path)) == 5


def test_iati_dollars_only_and_country_filter(data_dir, resolver):
    recs = iati.load(data_dir / "raw" / "iati", resolver, "SD", data_dir)
    assert len(recs) == 1
    r = recs[0]
    assert r.award_key == "72099919IO00001"
    assert r.partner == "united nations childrens fund"
    assert (r.obligated, r.disbursed) == (10_000_000, 9_500_000)  # the EUR transaction is skipped

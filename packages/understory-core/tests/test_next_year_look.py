import numpy as np
from understory_core.next_year_look import first_land_month, wait_shares


def test_first_land_month_takes_the_earliest_vegetation_or_bare_look():
    bare = np.zeros((12, 3), np.uint8)
    veg = np.zeros((12, 3), np.uint8)
    veg[4, 0] = 1
    bare[1, 0] = 1
    veg[5, 1] = 2
    assert first_land_month(bare, veg).tolist() == [1, 5, -1]


def test_wait_shares_by_march_and_by_june():
    month = np.array([0, 2, 3, 5, -1])
    s = wait_shares(month, np.ones(5, bool))
    assert s["alerts"] == 5
    assert s["share with a land look by end of March"] == 0.4
    assert s["share with a land look by end of June"] == 0.8
    assert wait_shares(month, np.zeros(5, bool)) == {"alerts": 0}


def test_site_days_keeps_only_the_asked_months(monkeypatch):
    from understory_core import s2_cloud
    from understory_core.public_coherence import SITES

    names = [
        "x/S2A_MSIL2A_20210115T100000_N0214_R000_T11ABC_20210115T120000.SAFE/a",
        "x/S2A_MSIL2A_20210815T100000_N0214_R000_T11ABC_20210815T120000.SAFE/a",
    ]
    seen = {}
    monkeypatch.setattr(s2_cloud, "site_squares", lambda site: ["11ABC"])

    def products(square, year=2020):
        seen["year"] = year
        return square, names

    monkeypatch.setattr(s2_cloud, "square_products", products)
    monkeypatch.setattr(s2_cloud, "read_scl", lambda name, site: np.full((1, 1), 4, np.uint8))
    monkeypatch.setattr(s2_cloud, "TILE_PX", 1)
    days = list(s2_cloud.site_days(SITES["amazon-para"], year=2021, months=(1,)))
    assert seen["year"] == 2021
    assert [m for m, _ in days] == [0]

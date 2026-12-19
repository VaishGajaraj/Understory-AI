import numpy as np
import pytest
from understory_core.s2_cloud import SCENE_2021, check_cache


def test_cache_for_another_year_or_month_set_is_refused(tmp_path):
    path = tmp_path / "site.npz"
    np.savez(path, year=np.int16(2021), months=np.array([1, 2, 3, 4, 5, 6], dtype=np.int16))
    data = np.load(path)
    check_cache(path, data, 2021, np.array([1, 2, 3, 4, 5, 6], dtype=np.int16))
    with pytest.raises(ValueError, match="months"):
        check_cache(path, data, 2021, np.arange(1, 13, dtype=np.int16))
    with pytest.raises(ValueError, match="holds 2021"):
        check_cache(path, data, 2020, np.array([1, 2, 3, 4, 5, 6], dtype=np.int16))


def test_a_cache_that_does_not_say_its_year_is_refused(tmp_path):
    path = tmp_path / "old.npz"
    np.savez(path, bare=np.zeros(1))
    with pytest.raises(ValueError, match="does not record its year"):
        check_cache(path, np.load(path), 2021, np.arange(1, 13, dtype=np.int16))


def test_a_cache_short_of_its_listed_products_is_refused(tmp_path):
    from understory_core.s2_cloud import _check_complete

    path = tmp_path / "site.npz"
    np.savez(path, products=np.int64(431), listed=np.int64(434))
    with pytest.raises(ValueError, match="431 of 434"):
        _check_complete(path, np.load(path))
    np.savez(path, products=np.int64(434))
    with pytest.raises(ValueError, match="listed"):
        _check_complete(path, np.load(path))
    np.savez(path, products=np.int64(434), listed=np.int64(434))
    _check_complete(path, np.load(path))


def test_a_product_that_will_not_open_stops_the_run_as_an_io_error(monkeypatch):
    import understory_core.s2_cloud as s2
    from understory_core.public_coherence import SITES

    def broken(name, site):
        raise OSError("HTTP 503")

    monkeypatch.setattr(s2, "read_scl", broken)
    with pytest.raises(s2.ProductReadError, match="EXCLUDED_PRODUCTS") as caught:
        s2._read_product("S2A_x", SITES["amazon-para"])
    assert isinstance(caught.value, OSError), "the plot screener catches it per tile"

    def bug(name, site):
        raise KeyError("transform")

    monkeypatch.setattr(s2, "read_scl", bug)
    with pytest.raises(KeyError):
        s2._read_product("S2A_x", SITES["amazon-para"])


def test_mgrs_zone_exceptions_for_norway_and_svalbard():
    from understory_core.s2_cloud import utm_zones

    zones = utm_zones(np.array([60.0, 78.0, 78.0, 78.0]), np.array([5.0, 10.0, 25.0, 40.0]))
    assert zones.tolist() == [32, 33, 35, 37]


def test_mgrs_band_x_reaches_84_north():
    from understory_core.s2_cloud import mgrs_squares

    (square,) = mgrs_squares(np.array([81.0]), np.array([15.0]))
    assert square[2] == "X"
    with pytest.raises(ValueError, match="outside the MGRS bands"):
        mgrs_squares(np.array([85.0]), np.array([15.0]))


def test_the_two_2021_halves_cover_the_year_once():
    months = [m for _, half in SCENE_2021 for m in half]
    assert sorted(months) == list(range(1, 13))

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


def test_legacy_cache_without_stamps_is_trusted(tmp_path):
    path = tmp_path / "old.npz"
    np.savez(path, bare=np.zeros(1))
    check_cache(path, np.load(path), 2021, np.arange(1, 13, dtype=np.int16))


def test_the_two_2021_halves_cover_the_year_once():
    months = [m for _, half in SCENE_2021 for m in half]
    assert sorted(months) == list(range(1, 13))

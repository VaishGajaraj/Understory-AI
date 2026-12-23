import pytest
from understory_detect.intervals import median_range, wilson


def test_wilson_matches_the_published_formula():
    lo, hi = wilson(8, 10)
    assert lo == pytest.approx(0.4902, abs=1e-4)
    assert hi == pytest.approx(0.9433, abs=1e-4)


def test_wilson_stays_inside_zero_and_one_at_the_ends():
    assert wilson(0, 5)[0] == 0.0
    assert wilson(1, 1)[1] == 1.0
    # One match out of one is not proof of high precision.
    assert wilson(1, 1)[0] == pytest.approx(0.2065, abs=1e-4)


def test_wilson_refuses_impossible_counts():
    with pytest.raises(ValueError):
        wilson(0, 0)
    with pytest.raises(ValueError):
        wilson(3, 2)


def test_median_range_uses_the_tabled_order_statistics():
    # Conover's table: for n = 20 the 95 % range runs from the 6th to the 15th value.
    assert median_range([float(v) for v in range(1, 21)]) == (6.0, 15.0)
    # n = 6 is the smallest sample with a 95 % range: the whole span.
    assert median_range([3.0, 1.0, 2.0, 6.0, 5.0, 4.0]) == (1.0, 6.0)


def test_median_range_is_none_below_six_values():
    assert median_range([1.0, 2.0, 3.0, 4.0, 5.0]) is None
    assert median_range([]) is None

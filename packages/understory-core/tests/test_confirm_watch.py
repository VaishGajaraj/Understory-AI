"""Code checks for alert confirmation (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.confirm_watch import confirmed, rates


def test_confirmed_needs_a_later_season_at_the_level() -> None:
    first = np.array([0, 0, 1, 1, 2, -1])
    ranks = [
        np.array([0.99, 0.99, 0.5, 0.5, 0.5, 0.99]),
        np.array([0.5, 0.995, 0.99, 0.99, 0.5, 0.99]),
        np.array([0.5, 0.5, 0.5, 0.991, 0.999, 0.99]),
    ]
    ok = confirmed(first, ranks, 0.99)
    # Spring alert 0 never ranks high again; alert 1 does in summer.
    # Summer alert 2 never ranks high in the fall; alert 3 does.
    # A fall alert has no later season, and an unflagged cell is never confirmed.
    assert ok.tolist() == [False, True, False, True, False, False]


def test_rates_score_found_clearings_and_false_alarms() -> None:
    flags = np.array([True, False, True, True])
    stable = np.array([True, True, False, False])
    cleared = ~stable
    assert rates(flags, stable, cleared) == {
        "2020 clearings found": 1.0,
        "false alarms on stable forest": 0.5,
    }


def test_rates_are_none_not_nan_for_an_empty_class() -> None:
    import json

    import numpy as np
    from understory_core.confirm_watch import rates

    flags = np.array([True, False])
    out = rates(flags, np.array([True, True]), np.array([False, False]))
    assert out["2020 clearings found"] is None
    assert "NaN" not in json.dumps(out)


def test_first_flag_season_flags_the_same_cells_as_the_sequential_watch() -> None:
    """optical_wait and the plot screener use first_flag_season unchecked, so the
    two must agree; any change to sequential_flags' draws breaks this test."""
    import numpy as np
    from understory_core.confirm_watch import SET, first_flag_season
    from understory_core.two_signal_sequential import SIGNAL_SETS, sequential_flags
    from understory_core.two_signal_watch import GROWING

    rng = np.random.default_rng(7)
    shape = (40, 40)
    names = {n for names in SIGNAL_SETS.values() for n in names}
    signals = {n: {s: rng.normal(size=shape) for s in GROWING} for n in names}
    forest = rng.random(shape) > 0.2
    first = first_flag_season(signals, forest)
    flags = sequential_flags(signals, forest)
    cleaned = flags[f"{SET} cleaned-watch"]
    np.testing.assert_array_equal(first >= 0, cleaned)

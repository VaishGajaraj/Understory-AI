"""Offline tests for whole-tile alert reliability at stricter rates; no network."""

from __future__ import annotations

import numpy as np
from understory_core import tile_alert_rates as tar


def test_stricter_rates_put_more_alerts_on_loss():
    rng = np.random.default_rng(7)
    shape = (100, 100)
    cleared = np.zeros(shape, bool)
    cleared[:, :10] = True
    old = np.zeros(shape, bool)
    old[:, 10:40] = True
    stable = ~(cleared | old)
    valid = np.ones(shape, bool)
    # Old clearings look half as open as new ones; the mask drops them.
    score = rng.normal(0.0, 1.0, shape) + 3.0 * cleared + 1.5 * old
    parts = {
        "2020 clearing": cleared,
        "other 2020 loss": np.zeros(shape, bool),
        "stable forest": stable,
        "cleared 2001-2019": old,
    }
    keep = ~old
    loose, strict = tar.rate_rows(score, stable, cleared, valid, parts, keep, rates=(0.01, 0.001))
    for row in (loose, strict):
        assert (
            row[tar.MASKED]["share of alerts on 2020 loss"]
            >= row[tar.NO_MASK]["share of alerts on 2020 loss"]
        )
        assert row[tar.MASKED]["2020 clearings found"] == row[tar.NO_MASK]["2020 clearings found"]
    assert (
        strict[tar.NO_MASK]["share of alerts on 2020 loss"]
        > loose[tar.NO_MASK]["share of alerts on 2020 loss"]
    )
    assert strict[tar.NO_MASK]["alerts"] < loose[tar.NO_MASK]["alerts"]

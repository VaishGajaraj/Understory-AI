"""One rule for turning a stable-forest sample into a threshold at a false-alarm rate.

Every study sets its threshold here, so a stated rate means the same thing
everywhere: the threshold is a value of the sample (the inverted-CDF
quantile), cells above it are flagged, and cells tied at it are flagged in
the share that makes the sample's own false-alarm rate exactly the target.
Coherence is stored in 0.01 steps, so whole runs of cells can tie at the
threshold; flagging none of them, as a plain ``score > threshold`` does, runs
the detector at a lower rate than stated (as low as a sixth of it at 0.1 %
in the Congo basin) and understates its recall.
"""

from __future__ import annotations

import numpy as np


def calibrate(reference: np.ndarray, rate: float) -> tuple[float, float]:
    """Threshold and tie share from a stable-forest sample: flag above, and that share of ties.

    Linear interpolation would put the threshold between two values when the
    quantile falls between them, leave no ties to share, and flag more than
    ``rate`` of a small sample (4 % of 25 cells at 1 %).
    """
    if reference.size == 0:
        raise ValueError("cannot set a threshold on an empty reference sample")
    threshold = float(np.quantile(reference, 1 - rate, method="inverted_cdf"))
    above = float((reference > threshold).mean())
    tied = float((reference == threshold).mean())
    share = 0.0 if tied == 0 else min(1.0, max(0.0, (rate - above) / tied))
    return threshold, share


def flagged_share(values: np.ndarray, threshold: float, share: float) -> float:
    """Expected share of ``values`` flagged by a threshold with ties counted in proportion."""
    if values.size == 0:
        return float("nan")
    return float((values > threshold).mean()) + share * float((values == threshold).mean())

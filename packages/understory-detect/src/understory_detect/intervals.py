"""Confidence ranges for the go/no-go numbers.

A benchmark with a handful of labels can show 100 % precision or a 40-day lead
by luck. Each kill criterion therefore asks how sure the number is before it
reads PASS or FAIL, using two standard ranges:

- **A share** (precision is matches / detections) gets the Wilson score
  interval (Wilson 1927). Brown, Cai & DasGupta (2001) compare the usual
  choices and recommend it for small samples, where the textbook
  "p plus or minus 1.96 standard errors" range is badly wrong. Olofsson et al.
  (2014) ask land-change accuracy reports to give such ranges, not bare
  percentages.
- **A median** (the lead over optical alerts) gets the distribution-free range
  between two order statistics (Conover 1999, section 3.2): with n sorted
  values, the k-th smallest and k-th largest bracket the median at the chosen
  confidence, with k set from the binomial distribution. It needs no
  assumption about the shape of the lead times, and it has no 95 % range at
  all below six values.

References
----------
Brown, L. D., Cai, T. T. & DasGupta, A. (2001). Interval estimation for a
    binomial proportion. Statistical Science 16(2), 101-133.
Conover, W. J. (1999). Practical Nonparametric Statistics, 3rd ed. Wiley.
Olofsson, P. et al. (2014). Good practices for estimating area and assessing
    accuracy of land change. Remote Sensing of Environment 148, 42-57.
Wilson, E. B. (1927). Probable inference, the law of succession, and
    statistical inference. Journal of the American Statistical Association
    22(158), 209-212.
"""

from __future__ import annotations

import math

# Two-sided 95 %: the normal quantile Wilson's range uses.
Z_95 = 1.959963984540054
CONFIDENCE = 0.95


def wilson(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score range for a share of ``successes`` out of ``trials``."""
    if trials <= 0:
        raise ValueError("a share needs at least one trial")
    if not 0 <= successes <= trials:
        raise ValueError("successes must lie between 0 and trials")
    p = successes / trials
    z2 = z * z
    centre = (p + z2 / (2 * trials)) / (1 + z2 / trials)
    half = (z / (1 + z2 / trials)) * math.sqrt(p * (1 - p) / trials + z2 / (4 * trials * trials))
    return max(0.0, centre - half), min(1.0, centre + half)


def median_range(values: list[float], confidence: float = CONFIDENCE) -> tuple[float, float] | None:
    """Order-statistic range for the median, or None when there are too few values.

    With n values, the median lies between the k-th smallest and the k-th
    largest with probability 1 - 2 * P(B <= k - 1), B ~ Binomial(n, 1/2). The
    largest k that keeps that at or above ``confidence`` is used, so the range
    is as narrow as the confidence allows. Below n = 6 even the full span
    (k = 1) covers the median only 1 - 2 / 2**n < 95 % of the time.
    """
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return None
    alpha = 1.0 - confidence
    best: int | None = None
    cumulative = 0.0
    for k in range(1, n // 2 + 1):
        # cumulative = P(B <= k - 1)
        cumulative += math.comb(n, k - 1) / 2**n
        if 2 * cumulative <= alpha:
            best = k
        else:
            break
    if best is None:
        return None
    return ordered[best - 1], ordered[n - best]

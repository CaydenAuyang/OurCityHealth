"""Intervals for shares, and the rule for which points a chart draws.

The news method spec (``docs/news/METHOD_SPEC.md``, section E) draws a point only where its
interval is narrow enough, by the NCHS Data Presentation Standards for Proportions (Parker et
al. 2017, Vital and Health Statistics 2(175)); the lines are in ``config/news_spec.yml``.

* ``korn_graubard``: the Clopper-Pearson interval at the effective sample size, which is how
  NCHS puts an interval on a proportion estimated from a complex design (Korn and Graubard
  1998). The degrees-of-freedom adjustment is left out: it matters for surveys with few
  clusters, and here every outlet-month is its own stratum.
* ``nchs_present``: whether a point is drawn.

No scipy: the beta quantile is found by bisection on the regularized incomplete beta function,
computed with the continued fraction of Numerical Recipes (Press et al., section 6.4).
"""

from __future__ import annotations

import math
from collections.abc import Mapping

_EPS = 3e-14
_TINY = 1e-300


def _betacf(a: float, b: float, x: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > _TINY else _TINY)
    h = d
    for m in range(1, 1000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = 1.0 + aa / c
        c = c if abs(c) > _TINY else _TINY
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = 1.0 + aa / c
        c = c if abs(c) > _TINY else _TINY
        dl = d * c
        h *= dl
        if abs(dl - 1.0) < _EPS:
            return h
    raise ArithmeticError(f"incomplete beta did not converge (a={a}, b={b}, x={x})")


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b), for a, b > 0 and 0 <= x <= 1."""
    if not (a > 0 and b > 0):
        raise ValueError("a and b must be positive")
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x)
    ln += b * math.log1p(-x)
    front = math.exp(ln)
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    """The q quantile of Beta(a, b), by bisection (to about 1e-12)."""
    if not 0.0 <= q <= 1.0:
        raise ValueError("q must be in [0, 1]")
    if q == 0.0:
        return 0.0
    if q == 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if betainc(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-12:
            break
    return 0.5 * (lo + hi)


def clopper_pearson(x: float, n: float, level: float = 0.95) -> tuple[float, float]:
    """Exact binomial interval for x successes in n trials. x and n may be fractional, as
    they are at an effective sample size."""
    if n <= 0:
        return 0.0, 1.0
    x = min(max(x, 0.0), n)
    a = (1.0 - level) / 2.0
    lo = 0.0 if x <= 0 else beta_ppf(a, x, n - x + 1.0)
    hi = 1.0 if x >= n else beta_ppf(1.0 - a, x + 1.0, n - x)
    return lo, hi


def gammaincc(a: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x) (Numerical Recipes 6.2: series below a + 1,
    continued fraction above)."""
    if x <= 0:
        return 1.0
    if math.isinf(x):
        return 0.0
    gln = math.lgamma(a)
    if x < a + 1.0:
        term = total = 1.0 / a
        ap = a
        for _ in range(10000):
            ap += 1.0
            term *= x / ap
            total += term
            if abs(term) < abs(total) * _EPS:
                break
        return max(0.0, 1.0 - total * math.exp(-x + a * math.log(x) - gln))
    b = x + 1.0 - a
    c = 1.0 / _TINY
    d = 1.0 / b
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = _TINY if abs(d) < _TINY else d
        c = b + an / c
        c = _TINY if abs(c) < _TINY else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < _EPS:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def chi2_sf(x: float, df: float) -> float:
    """Chance a chi-square variable with ``df`` degrees of freedom exceeds x."""
    return gammaincc(df / 2.0, x / 2.0)


def effective_n(p: float, variance: float, n_nominal: float) -> float:
    """p(1 - p) / variance, the size a simple random sample would need for the same
    precision, capped at the nominal size as NCHS does ("the effective sample size should be
    capped at the actual sample size", NHANES reliability tutorial). When p is 0 or 1, or
    there is no sampling variance (every item read), it is the nominal size."""
    if p <= 0.0 or p >= 1.0 or n_nominal <= 0 or variance <= 0.0:
        return float(max(n_nominal, 0.0))
    return min(p * (1.0 - p) / variance, float(n_nominal))


def korn_graubard(
    p: float, variance: float, n_nominal: float, level: float = 0.95
) -> tuple[float, float]:
    """Clopper-Pearson at the effective sample size (Korn and Graubard 1998)."""
    n_eff = effective_n(p, variance, n_nominal)
    return clopper_pearson(p * n_eff, n_eff, level)


def nchs_present(
    p: float, lo: float, hi: float, n_nominal: float, n_eff: float, rule: Mapping
) -> tuple[bool, str]:
    """Whether a point is drawn, and the reason when it is not (NCHS 2017, as set in
    ``news_spec.yml`` interval)."""
    if n_nominal < rule["min_items"]:
        return False, f"fewer than {rule['min_items']} items"
    if n_eff < rule["min_effective_items"]:
        return False, f"effective sample size under {rule['min_effective_items']}"
    width = hi - lo
    if width >= rule["max_width"]:
        return False, f"interval {rule['max_width']} wide or more"
    # A share of 0 has no relative width; NCHS hides it unless the interval is narrow.
    if width > rule["present_width"] and (p <= 0 or width / p > rule["max_relative_width"]):
        return False, f"interval wider than {rule['max_relative_width']} times the share"
    return True, ""

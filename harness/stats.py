"""p99 by nearest rank and a distribution-free upper 95% bound (spec §4.7)."""
from __future__ import annotations
import math


def nearest_rank(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[max(1, math.ceil(q * len(s))) - 1]


def upper_bound_index(n: int, q: float = 0.99, conf: float = 0.975) -> int | None:
    """Smallest 1-based u with P(Binomial(n,q) <= u-1) >= conf; None if u > n (insufficient n)."""
    if n <= 0:
        return None
    if n > 1000:
        mu, sd = n * q, math.sqrt(n * q * (1 - q))
        u = math.ceil(mu + 1.959964 * sd + 0.5) + 1
        return u if u <= n else None
    cdf = 0.0
    for k in range(0, n + 1):
        cdf += math.comb(n, k) * q ** k * (1 - q) ** (n - k)
        if cdf >= conf:
            u = k + 1
            return u if u <= n else None
    return None


def p99_with_bound(xs: list[float]) -> dict:
    s = sorted(xs)
    n = len(s)
    u = upper_bound_index(n)
    return {"n": n, "p50": nearest_rank(s, 0.5), "p99": nearest_rank(s, 0.99),
            "p99_upper95": s[u - 1] if u else None, "insufficient_n": u is None}

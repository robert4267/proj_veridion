"""Wilson score interval. Used instead of p ± z·se, which leaves [0, 1] at n = 8 or 30."""
from __future__ import annotations

import math


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for k successes out of n trials (95% by default)."""
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= k <= n:
        raise ValueError("k must be between 0 and n")
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    # Exact at the edges: float rounding would otherwise give 0.9999999999999999 at k = n.
    lo = 0.0 if k == 0 else max(0.0, centre - half)
    hi = 1.0 if k == n else min(1.0, centre + half)
    return lo, hi


def rate(k: int, n: int, digits: int = 1) -> dict:
    """k/n as a summary dict: count, percentage and Wilson 95% bounds in percent."""
    if n == 0:
        if k != 0:
            raise ValueError("k must be 0 when n is 0")
        return {"k": k, "n": n, "pct": None, "wilson95_pct": None}
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "pct": round(100 * k / n, digits),
            "wilson95_pct": [round(100 * lo, digits), round(100 * hi, digits)]}

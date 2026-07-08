#!/usr/bin/env python3
"""Eval statistics helpers — single home: fableopus-evidence-and-methodology.

Stdlib only; runs on any Python >= 3.8. All math is standard textbook statistics
(Wilson score interval, pooled two-proportion z-test, unbiased pass@k estimator).

Usage:
  python3 evalstats.py ci <passes> <n>              Wilson 95% CI for a pass rate
  python3 evalstats.py compare <x1> <n1> <x2> <n2>  two-proportion z-test (B vs A)
  python3 evalstats.py passk <n> <c> <k>            unbiased pass@k from n samples, c passing
  python3 evalstats.py table                        reprint the CI half-width table
"""
import math
import sys

Z = 1.96  # two-sided 95%


def wilson(p_hat: float, n: int):
    """Wilson score 95% interval. Returns (lo, hi, halfwidth = half the interval width)."""
    z2 = Z * Z
    denom = 1 + z2 / n
    center = (p_hat + z2 / (2 * n)) / denom
    half = (Z * math.sqrt(p_hat * (1 - p_hat) / n + z2 / (4 * n * n))) / denom
    return max(0.0, center - half), min(1.0, center + half), half


def two_prop_z(x1: int, n1: int, x2: int, n2: int) -> float:
    """Pooled two-proportion z statistic for H0: p1 == p2. Positive z = variant 2 higher."""
    pp = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
    return (x2 / n2 - x1 / n1) / se


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator: 1 - C(n-c, k) / C(n, k). Requires n >= k."""
    if n < k:
        raise ValueError(f"need n >= k (got n={n}, k={k})")
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def print_table():
    print(f"{'n':>4} {'p_hat':>5} | {'Wald hw':>8} | {'Wilson 95% CI':>16} {'Wilson hw':>9}")
    for p in (0.5, 0.9):
        for n in (10, 20, 50, 100):
            lo, hi, hw = wilson(p, n)
            wald = Z * math.sqrt(p * (1 - p) / n)
            print(f"{n:>4} {p:>5} | {wald:8.3f} | [{lo:6.3f}, {hi:6.3f}] {hw:9.3f}")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, args = argv[1], [float(a) for a in argv[2:]]
    if cmd == "ci" and len(args) == 2:
        x, n = int(args[0]), int(args[1])
        lo, hi, hw = wilson(x / n, n)
        print(f"pass rate {x}/{n} = {x / n:.3f}; Wilson 95% CI [{lo:.3f}, {hi:.3f}] (half-width {hw:.3f})")
        if n < 10:
            print("WARNING: n < 10 — below the minimum-n rule; do not quote this rate as evidence.")
    elif cmd == "compare" and len(args) == 4:
        x1, n1, x2, n2 = (int(a) for a in args)
        z = two_prop_z(x1, n1, x2, n2)
        verdict = "significant at 95%" if abs(z) >= Z else "NOT significant at 95% (difference may be noise)"
        print(f"A: {x1}/{n1} = {x1 / n1:.3f}  B: {x2}/{n2} = {x2 / n2:.3f}  z = {z:.2f}  -> {verdict}")
        for label, x, n in (("A", x1, n1), ("B", x2, n2)):
            p = x / n
            if min(n * p, n * (1 - p)) < 5:
                print(f"WARNING: arm {label} has n*p or n*(1-p) < 5 — normal approximation is shaky; get more samples.")
    elif cmd == "passk" and len(args) == 3:
        n, c, k = (int(a) for a in args)
        print(f"pass@{k} from n={n} samples with c={c} passing = {pass_at_k(n, c, k):.4f}")
    elif cmd == "table":
        print_table()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

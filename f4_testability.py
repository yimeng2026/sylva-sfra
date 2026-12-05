# -*- coding: utf-8 -*-
"""
SFRA F4 — GRIMMER testability & self-test (v3).

Distinguishes two very different things:
  (A) implementation correctness  -> perturb BEYOND the tolerance, must be detected
  (B) intrinsic resolution of the test -> how large a rounding-induced tolerance is,
      and therefore WHICH ROWS CAN CARRY ANY SIGNAL at all.

Definition used here: a (M,s,n) case is TESTABLE iff the total tolerance band
width 2*tol < 1.0, i.e. the interval of implied sum(x^2) can actually miss integers.
Otherwise the test is vacuous by construction and must not be counted as "compatible evidence".
"""
import math, random
from grimmer import grimmer_compatible, decimals


def tol_of(M, s, n, d_m=None, d_s=None):
    if d_m is None: d_m = decimals(M)
    if d_s is None: d_s = decimals(s)
    e_s = 0.5 * (10 ** -d_s)
    return (n - 1) * (2 * s * e_s + e_s * e_s)


def testable(M, s, n, d_m=None, d_s=None):
    return 2 * tol_of(M, s, n, d_m, d_s) < 1.0


def n_candidates(M, n, d_m=None):
    """How many integer values of sum(x) survive the mean's rounding box."""
    if d_m is None: d_m = decimals(M)
    e = 0.5 * (10 ** -d_m)
    lo = math.ceil((M - e) * n - 1e-9)
    hi = math.floor((M + e) * n + 1e-9)
    return max(0, hi - lo + 1)


def selftest(seed=13, trials=6000):
    rng = random.Random(seed)
    tested = fp = 0
    unt = 0
    # sensitivity split by number of admissible integer sums (k candidates)
    stat = {1: [0, 0], 2: [0, 0], "many": [0, 0]}
    for _ in range(trials):
        n = rng.choice([5, 8, 10, 12, 15, 20, 24, 30, 40, 50, 60, 80, 100, 150])
        base = rng.randint(0, 40)
        xs = [rng.randint(base, base + 40) for _ in range(n)]
        mean = sum(xs) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
        d_m = rng.choice([1, 2]); d_s = rng.choice([1, 2, 3])
        M, S = round(mean, d_m), round(sd, d_s)
        tested += 1
        if grimmer_compatible(M, S, n, d_m, d_s) is not True:
            fp += 1
        if not testable(M, S, n, d_m, d_s):
            unt += 1
        # sensitivity probe: move SD so the implied sum(x^2) shifts by MORE than
        # (tolerance + one integer gap). Any smaller shift is legitimately undetectable.
        t = tol_of(M, S, n, d_m, d_s)
        need = (t + 1.05) / max(n - 1, 1)                      # required increase in s^2
        S2 = round(math.sqrt(S * S + need), d_s)
        if S2 <= S:
            continue
        if testable(M, S, n, d_m, d_s):
            k = n_candidates(M, n, d_m)
            key = 1 if k == 1 else (2 if k == 2 else "many")
            stat[key][0] += 1
            if grimmer_compatible(M, S2, n, d_m, d_s) is False:
                stat[key][1] += 1

    print(f"[F4 selftest] cases: {tested}")
    print(f"[F4 selftest] false positives on LEGAL integer-derived data: {fp} ({fp/tested:.4%})")
    print(f"[F4 selftest] NOT testable (tolerance band >= 1.0): {unt}/{tested} = {unt/tested:.1%}")
    for key in (1, 2, "many"):
        d, c = stat[key]
        if d:
            print(f"[F4 selftest] beyond-tolerance detection | k-candidates={key}: {c}/{d} = {c/d:.1%}")
    # correctness criterion: with a UNIQUE integer sum the test must be exact
    d1, c1 = stat[1]
    ok = fp == 0 and d1 > 0 and c1 / d1 >= 0.98
    print("[F4 SELFTEST]", "PASS" if ok else "FAIL",
          "(criterion: 0 false positives AND >=98% detection when sum(x) is uniquely determined)")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if selftest() else 1)

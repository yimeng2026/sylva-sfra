# -*- coding: utf-8 -*-
"""
SFRA F4 — GRIMMER verification suite (v4).

Findings that shaped this version:
  * v1 (continuous mean propagation) was VACUOUS: tolerance explodes with n.
  * v2 correct formulation: 0 false positives on legal integer-derived data.
  * random "beyond-tolerance" perturbations are a BAD sensitivity probe: when the
    tolerance band width approaches 1.0, a shifted band almost always still covers
    some integer, so low detection is arithmetic inevitability, not an implementation bug.
  => sensitivity must be probed by CONSTRUCTED counterexamples, and applicability must
     be reported as a function of the tolerance band width.

Two hard criteria:
  (1) SPECIFICITY: legal rounded integer data -> must be judged compatible (0 FP).
  (2) SENSITIVITY: constructed cases whose implied sum(x^2) sits mid-gap, at distance
      > tolerance from every integer -> must be judged incompatible (100% detected).
Plus a descriptive measure:
  (3) APPLICABILITY: share of rows where band width 2*tol < 0.5 (informative),
      < 1.0 (weakly informative), >= 1.0 (vacuous).
"""
import math, random, sys
from grimmer import grimmer_compatible, decimals


def tol_of(M, s, n, d_m, d_s):
    e_s = 0.5 * (10 ** -d_s)
    return (n - 1) * (2 * s * e_s + e_s * e_s)


def band_width(M, s, n, d_m, d_s):
    return 2 * tol_of(M, s, n, d_m, d_s)


def n_candidates(M, n, d_m):
    e = 0.5 * (10 ** -d_m)
    return max(0, math.floor((M + e) * n + 1e-9) - math.ceil((M - e) * n - 1e-9) + 1)


def make_legal(rng):
    n = rng.choice([5, 8, 10, 12, 15, 20, 24, 30, 40, 50, 60, 80, 100, 150])
    base = rng.randint(0, 40)
    xs = [rng.randint(base, base + 40) for _ in range(n)]
    mean = sum(xs) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
    d_m, d_s = rng.choice([1, 2]), rng.choice([1, 2, 3])
    return round(mean, d_m), round(sd, d_s), n, d_m, d_s


def make_counterexample(rng):
    """Build (M,S,n) whose ROUNDED values still force sum(x^2) far from every integer.

    The post-rounding base must be verified, otherwise rounding quietly moves it
    back inside a tolerance band and the 'counterexample' is no longer impossible.
    """
    for _ in range(6000):
        n = rng.choice([4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20])
        d_s = rng.choice([1, 2])
        k = rng.randint(n, n * 40)                      # sum(x)
        Q = rng.randint(k, k + 4 * n)                   # nearest integer of interest
        ss2 = (Q + 0.5 - (k * k) / n) / (n - 1)
        if ss2 <= 0.01:
            continue
        S = round(math.sqrt(ss2), d_s)
        M = round(k / n, 1)
        if S <= 0 or n_candidates(M, n, 1) != 1:
            continue
        t = tol_of(M, S, n, 1, d_s)
        base = (n - 1) * S * S + (k * k) / n            # ACTUAL base after rounding
        dist = abs(base - round(base))                  # distance to nearest integer
        if dist > t + 1e-6 and 2 * t < 1.0:             # genuinely impossible & testable
            return M, S, n, 1, d_s, base, t
    return None


def suite(seed=21, trials=5000):
    rng = random.Random(seed)
    legal_fp = 0; legal = 0
    bw = {"informative(<0.5)": 0, "weak(0.5-1)": 0, "vacuous(>=1)": 0}
    for _ in range(trials):
        M, S, n, d_m, d_s = make_legal(rng)
        legal += 1
        if grimmer_compatible(M, S, n, d_m, d_s) is not True:
            legal_fp += 1
        w = band_width(M, S, n, d_m, d_s)
        if w < 0.5: bw["informative(<0.5)"] += 1
        elif w < 1.0: bw["weak(0.5-1)"] += 1
        else: bw["vacuous(>=1)"] += 1

    ce = ce_caught = 0
    for _ in range(1500):
        c = make_counterexample(rng)
        if c is None: continue
        M, S, n, d_m, d_s, Qstar, t = c
        ce += 1
        if grimmer_compatible(M, S, n, d_m, d_s) is False:
            ce_caught += 1

    print(f"[F4] SPECIFICITY  legal rounded integer cases: {legal}, false positives: {legal_fp} ({legal_fp/legal:.4%})")
    print(f"[F4] SENSITIVITY  constructed impossible-sum cases: {ce}, detected: {ce_caught} "
          f"({ce_caught/max(ce,1):.1%})")
    print("[F4] APPLICABILITY band width on legal data:",
          ", ".join(f"{k}={v/trials:.1%}" for k, v in bw.items()))
    ok = legal_fp == 0 and ce > 0 and ce_caught == ce
    print("[F4 VERIFY]", "PASS" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if suite() else 1)

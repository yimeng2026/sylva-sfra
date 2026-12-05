# -*- coding: utf-8 -*-
"""
SFRA F4 — GRIMMER-style sum-of-squares test (v2, corrected).

WHY v1 WAS WRONG (kept for the audit trail):
  v1 propagated the mean's rounding error continuously into n*mean^2. For typical
  n (20-150) and means (tens), that tolerance alone exceeds 1.0, so the interval
  always contains an integer -> the test is vacuous (selftest caught 0/1333).

CORRECT FORMULATION
  For integer-valued data:
      S1 = sum(x)      is an integer            -> GRIM constraint on the mean
      S2 = sum(x^2)    is a non-negative integer -> GRIMMER constraint
  Given reported (mean M rounded to d_m, SD s rounded to d_s, n):
      candidate S1 values = { k in Z : |k/n - M| <= 0.5*10^-d_m }     (usually 0 or 1 elements)
      for each k:  S2 = (n-1)*s^2 + k^2/n
      tolerance on (n-1)*s^2 from SD rounding:  (n-1)*(2*s*e_s + e_s^2)
      compatible iff some integer S2 lies in [S2_hat - tol, S2_hat + tol]
      plus the feasibility bound S2 >= S1^2/n (variance >= 0) and, for integers,
      S2 >= k^2/n with (S2, S1) parity-free but requiring S2*n - S1^2 >= 0.

Self-test is MANDATORY: legal rounded integer data must give ~0 false positives,
and perturbed SD must be detected at a high rate.
"""
import math, random, argparse


def decimals(s):
    s = str(s).strip()
    return len(s.split(".")[1]) if "." in s else 0


def grimmer_compatible(M, s, n, d_m=None, d_s=None):
    """True if integer data could produce the reported (mean, SD, n). None if undecidable."""
    if not (n and n >= 2) or M is None or s is None or s <= 0:
        return None
    if d_m is None:
        d_m = decimals(M)
    if d_s is None:
        d_s = decimals(s)
    e_m = 0.5 * (10 ** -d_m)
    e_s = 0.5 * (10 ** -d_s)

    lo_k = math.ceil((M - e_m) * n - 1e-9)
    hi_k = math.floor((M + e_m) * n + 1e-9)
    if lo_k > hi_k:
        return False          # GRIM already fails: no integer sum possible

    for k in range(lo_k, hi_k + 1):
        base = (n - 1) * s * s + (k * k) / n
        tol = (n - 1) * (2 * s * e_s + e_s * e_s)
        a, b = base - tol, base + tol
        if a < (k * k) / n:          # variance >= 0 floor
            a = (k * k) / n
        if math.ceil(a - 1e-9) <= math.floor(b + 1e-9):
            return True
    return False


def grim_compatible(M, n, d_m=None):
    if d_m is None:
        d_m = decimals(M)
    e = 0.5 * (10 ** -d_m)
    return math.ceil((M - e) * n - 1e-9) <= math.floor((M + e) * n + 1e-9)


# ---------------------------------------------------------------- self test
def selftest(seed=11, trials=6000, verbose=True):
    rng = random.Random(seed)
    tested = fp = 0
    pert = caught = 0
    fps = []
    for _ in range(trials):
        n = rng.choice([8, 12, 15, 20, 24, 30, 40, 50, 60, 80, 100, 150])
        base = rng.randint(0, 40)
        xs = [rng.randint(base, base + 40) for _ in range(n)]
        mean = sum(xs) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
        d_m = rng.choice([1, 2])
        d_s = rng.choice([1, 2, 3])
        M, S = round(mean, d_m), round(sd, d_s)
        ok = grimmer_compatible(M, S, n, d_m, d_s)
        tested += 1
        if ok is not True:
            fp += 1
            if len(fps) < 4:
                fps.append((n, M, S, d_m, d_s, ok))
        # perturb SD beyond its own rounding box
        step = (0.5 * 10 ** -d_s) * rng.choice([8, 20, 50])
        S2 = round(S + step, d_s)
        pert += 1
        if grimmer_compatible(M, S2, n, d_m, d_s) is False:
            caught += 1

    if verbose:
        print(f"[GRIMMER v2 selftest] legal rounded cases: {tested}")
        print(f"[GRIMMER v2 selftest] FALSE POSITIVES: {fp} ({fp/tested:.4%})")
        print(f"[GRIMMER v2 selftest] perturbed SD detected: {caught}/{pert} ({caught/pert:.1%})")
        if fps:
            print("  fp examples (n,M,S,dm,ds,result):", fps)
    passed = (fp == 0) and caught >= 0.9 * pert
    print("[GRIMMER v2 SELFTEST]", "PASS" if passed else "FAIL - do not use on real data")
    return passed


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        raise SystemExit(0 if selftest() else 1)
    print("n=7 mean=2.33 (GRIM-incompatible):", grim_compatible(2.33, 7), grimmer_compatible(2.33, 1.0, 7, 2, 1))
    print("n=10 mean=3.0 sd=1.0 exact:", grimmer_compatible(3.0, 1.0, 10, 1, 1))

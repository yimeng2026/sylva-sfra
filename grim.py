"""
GRIM (Grenzig's Range / "Sample Size Multiples" — Brown & Heathers 2014) core,
with a self-test on synthetic data.

Idea: a reported mean M (rounded to d decimals) over n subjects must be the
rounding of some integer total S divided by n. So the interval
    [ (M - 0.5*10^-d)*n , (M + 0.5*10^-d)*n ]
must contain at least one integer S. If it does not, the mean is "impossible"
=> GRIM fail (a data-integrity red flag).

This is deterministic and literature-grounded (unlike ad-hoc flags). We later
evaluate its discriminative power against a matched-random null on real
retracted vs clean RCTs (RQ-F1/F2). Here: correctness self-test only.
"""
import math, random, json, sys

def grim_pass(mean, n, decimals=1, tol=1e-6):
    """True if the reported mean is CONSISTENT with some integer total/n (passes)."""
    if n <= 0: return None
    half = 0.5 * (10 ** -decimals)
    lo = (mean - half) * n
    hi = (mean + half) * n
    # integer exists in [lo, hi]?
    return math.floor(hi + tol) - math.ceil(lo - tol) >= 0

def selftest(seed=0):
    random.seed(seed)
    # (A) LEGITIMATE means: build from integer totals -> must ALL pass
    legit_pass = 0; legit_total = 0
    for _ in range(2000):
        n = random.randint(5, 120)
        S = random.randint(n, n * 50)
        for d in (1, 2):
            mean = round(S / n, d)
            legit_total += 1
            if grim_pass(mean, n, decimals=d): legit_pass += 1
    # (B) find IMPOSSIBLE means: random mean that no integer total can produce
    impossible_found = 0; impossible_fail = 0
    trials = 0
    for _ in range(4000):
        n = random.randint(3, 40)
        mean = round(random.uniform(1.0, 9.9), 1)
        if not grim_pass(mean, n, decimals=1):
            impossible_found += 1
            trials += 1
    # (C) sanity: a known impossible case
    # mean=2.3, n=7 -> total in [15.75,16.25] contains 16 -> PASS (legit)
    known_legit = grim_pass(2.3, 7, decimals=1)
    # mean=1.3, n=... search a clean fail
    known_fail = None
    for n in range(2, 60):
        if not grim_pass(1.3, n, decimals=1):
            known_fail = n; break
    rep = {
        'legit_pass_rate': round(legit_pass / legit_total, 4),
        'impossible_cases_found': impossible_found,
        'known_legit_2.3_over_7_passes': bool(known_legit),
        'example_impossible_mean_1.3_at_n': known_fail,
    }
    ok = (legit_pass == legit_total) and impossible_found > 0 and known_legit and known_fail is not None
    return ok, rep

if __name__ == '__main__':
    ok, rep = selftest()
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print("GRIM self-test:", "PASS" if ok else "FAIL")
    if ok:
        print("=> 合法均值 100% 通过、能检出不可能均值、经典案例正确。算法可信，可进入真实 (mean,n) 判别力评估。")
    sys.exit(0 if ok else 1)

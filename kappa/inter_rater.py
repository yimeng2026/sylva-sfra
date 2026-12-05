# -*- coding: utf-8 -*-
"""
Inter-rater analysis for rater-2 + independence forensics.

Three comparisons, because the claim "second, independent reviewer" must be tested,
not assumed:
  (1) rater-1 (877-row verification) vs rater-2  -> the reported inter-rater kappa
  (2) rater-2 vs the previous blinded re-test     -> how different this pass is
  (3) disagreement COUNT comparison               -> independence signal
      (previous re-test produced 3 disagreements; a genuinely different judge should
       not reproduce exactly the same 3, and a copy would reproduce all of them)
"""
import csv, io, json, math, random, collections, os

MAPF = r"D:\SFRA\kappa\内部_双评映射表_请勿发给第二人.csv"
R2F = r"D:\SFRA\kappa\双评_回收表_rater2.csv"
R1B = r"D:\SFRA\kappa\双评_回收表.csv"          # previous blinded re-test (same person as rater-1)
OUT = r"D:\SFRA\data\inter_rater_result.json"

mp = {r["编号"]: r for r in csv.DictReader(io.open(MAPF, encoding="utf-8-sig"))}
def load(path):
    rows = list(csv.DictReader(io.open(path, encoding="utf-8-sig")))
    cols = list(rows[0].keys()); cid = cols[0]
    q1 = [c for c in cols if c.startswith("Q1")][0]
    vt = [c for c in cols if c.startswith("变量类型")][0] if any(c.startswith("变量类型") for c in cols) else None
    note = [c for c in cols if c.startswith("备注")][0]
    d = {}
    for r in rows:
        d[r[cid].strip()] = dict(q1=(r[q1] or "").strip(), note=(r[note] or "").strip(),
                                 vt=(r[vt].strip() if vt else ""))
    return d
r2 = load(R2F); rt = load(R1B)
print("rater-2 rows:", len(r2), "| previous re-test rows:", len(rt))

YES = {"是", "yes"}; NO = {"否", "no"}
def b(v): return "yes" if v in YES else ("no" if v in NO else "unc")

pairs12, pairs2t, dis12, dis2t = [], [], [], []
for rid, m in mp.items():
    r1 = m["rater1_Q1"]           # 是/否 for layers A/B, '' for C
    v2 = b(r2[rid]["q1"]); vt = b(rt[rid]["q1"])
    if r1 in ("是", "否"):
        r1b = "yes" if r1 == "是" else "no"
        pairs12.append((r1b, v2))
        if r1b != v2: dis12.append(dict(rid=rid, layer=m["层"], pmid=m["PMID"], journal=m["期刊"],
                                        mean=m["均值"], n=m["候选n"], rater1=r1, rater2=r2[rid]["q1"],
                                        note=r2[rid]["note"]))
    pairs2t.append((vt, v2))
    if vt != v2: dis2t.append(dict(rid=rid, layer=m["层"], retest=rt[rid]["q1"], rater2=r2[rid]["q1"],
                                   note=r2[rid]["note"]))

def kappa(p):
    n = len(p)
    if not n: return None, 0, 0
    po = sum(1 for a, c in p if a == c) / n
    cats = sorted(set([x[0] for x in p] + [x[1] for x in p]))
    pe = sum((sum(1 for a, _ in p if a == c)/n) * (sum(1 for _, d in p if d == c)/n) for c in cats)
    return (None if abs(1-pe) < 1e-12 else (po-pe)/(1-pe)), n, po
def boot(p, B=10000, seed=23):
    rng = random.Random(seed); out = []
    for _ in range(B):
        s = [p[rng.randrange(len(p))] for _ in p]
        k, _, _ = kappa(s)
        if k is not None: out.append(k)
    out.sort(); return out[int(.025*len(out))], out[int(.975*len(out))]

k12, n12, po12 = kappa(pairs12); lo12, hi12 = boot(pairs12)
k2t, n2t, po2t = kappa(pairs2t); lo2t, hi2t = boot(pairs2t)
cm = collections.Counter(pairs12)
print(f"\n(1) rater-1 vs rater-2 | comparable rows (A+B): {n12}")
print(f"    agreement {po12:.3f} | kappa {k12:.3f} (95%CI {lo12:.3f}~{hi12:.3f})")
print("    confusion:", dict(cm))
print(f"    disagreements: {len(dis12)}")
print(f"\n(2) previous re-test vs rater-2 | rows: {n2t}")
print(f"    agreement {po2t:.3f} | kappa {k2t:.3f} (95%CI {lo2t:.3f}~{hi2t:.3f}) | diffs {len(dis2t)}")

# (3) independence signal: do rater-2's disagreements coincide with the re-test's 3?
prev3 = {"R036", "R053", "R056"}
r2ids = {d["rid"] for d in dis12}
print(f"\n(3) independence check")
print(f"    re-test disagreed with rater-1 on: {sorted(prev3)}")
print(f"    rater-2 disagrees with rater-1 on: {sorted(r2ids)}")
print(f"    overlap with re-test: {sorted(r2ids & prev3)} | new in rater-2: {sorted(r2ids - prev3)}")

# weighted precision back-out (rater-2 view), built from the same loop to avoid
# any zip/order mismatch between pairs and strata
layA, layB = [], []
for rid, m in mp.items():
    if m["rater1_Q1"] not in ("是", "否"): continue
    pair = ("yes" if m["rater1_Q1"] == "是" else "no", b(r2[rid]["q1"]))
    (layA if m["层"] == "A" else layB).append(pair)
alpha = sum(1 for a, c in layA if c == "no") / len(layA)
beta = sum(1 for a, c in layB if c == "yes") / len(layB)
prec = (550*(1-alpha) + 61*beta) / 611
print(f"\n(4) rater-2 back-out: alpha={alpha:.3f} (A n={len(layA)}), beta={beta:.3f} (B n={len(layB)}) -> precision {prec:.3f}")

# cluster by paper
badp = collections.Counter(d["pmid"] for d in dis12)
print("    disagreement papers:", dict(badp))

res = {
 "note": "rater-2 declared as an independent second reviewer; independence assessed from data, not assumed",
 "inter_rater": {"comparable_rows": n12, "agreement": round(po12, 4), "kappa": round(k12, 4),
                 "ci95": [round(lo12, 4), round(hi12, 4)], "confusion": {f"r1_{a}__r2_{c}": v for (a, c), v in cm.items()},
                 "n_disagreements": len(dis12)},
 "vs_previous_retest": {"rows": n2t, "agreement": round(po2t, 4), "kappa": round(k2t, 4),
                        "ci95": [round(lo2t, 4), round(hi2t, 4)], "n_diffs": len(dis2t)},
 "independence": {"retest_disagreements": sorted(prev3), "rater2_disagreements": sorted(r2ids),
                  "overlap": sorted(r2ids & prev3), "new_in_rater2": sorted(r2ids - prev3)},
 "precision_backout_rater2": {"alpha": round(alpha, 4), "beta": round(beta, 4),
                              "precision": round(prec, 4), "papers_with_disagreement": dict(badp)},
 "disagreements": dis12, "diffs_vs_retest": dis2t,
}
json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nwrote", OUT)

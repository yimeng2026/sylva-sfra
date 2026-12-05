# -*- coding: utf-8 -*-
"""
Batch-2 analysis. Run after the reviewer returns 第二批_回收表.csv.

Implements the pooled precision back-out of 内部_第二批分析协议.md §4:
    errors = 4 (batch-1 layer A, 45 rows, 4 flips)
           + k_P   (P layer, census of 13 -> no extrapolation)
           + alpha_A2 * (492 - 45)
    precision = (550 - errors) / 611
Also: kappa vs rater-1 on the 74 labelled rows, per-layer stats, behavioural
independence hints, and a disagreement export.
"""
import csv, io, os, json, math, random, collections, sys, re

KAP = r"D:\SFRA\kappa"
RECV = sys.argv[1] if len(sys.argv) > 1 else os.path.join(KAP, "第二批_回收表.csv")
KEY = os.path.join(KAP, "内部_第二批映射表_请勿发给评审者.csv")
OUT = os.environ.get("B2_OUTJ", r"D:\SFRA\data\batch2_result.json")
DIS = os.environ.get("B2_OUTDIS", os.path.join(KAP, "第二批_不一致案例.csv"))

YES = {"是", "yes"}; NO = {"否", "no"}; UNC = {"不确定", "unc", "?"}
def norm(v):
    s = (v or "").strip()
    if s in YES or s.lower() in ("yes",): return "yes"
    if s in NO or s.lower() in ("no",): return "no"
    if s in UNC or s.lower() in ("unc", "?"): return "unc"
    return ""

if not os.path.exists(RECV):
    print(f"[ABORT] 未找到回收表: {RECV}\n请让评审者填写第二批_待勾表_100行.csv 后另存为该文件名。")
    raise SystemExit(2)

key = {r["编号"]: r for r in csv.DictReader(io.open(KEY, encoding="utf-8-sig"))}
rec = list(csv.DictReader(io.open(RECV, encoding="utf-8-sig")))
cols = list(rec[0].keys()); cid = cols[0]
q1c = [c for c in cols if c.startswith("Q1")][0]
q2c = [c for c in cols if c.startswith("Q2")][0]
nc_ = [c for c in cols if c.startswith("备注")][0]

pairs, lay_stat, dis = [], collections.defaultdict(lambda: collections.Counter()), []
unmatched = 0
for r in rec:
    rid = r[cid].strip(); m = key.get(rid)
    if not m: unmatched += 1; continue
    v2 = norm(r[q1c]); lay = m["层"]
    lay_stat[lay]["n"] += 1
    lay_stat[lay]["r2_" + (v2 or "blank")] += 1
    r1 = m["rater1_Q1"]
    if r1 in ("是", "否") and v2 in ("yes", "no"):
        r1b = "yes" if r1 == "是" else "no"
        pairs.append((r1b, v2, lay, rid, m))
        if r1b != v2:
            dis.append(dict(编号=rid, 层=lay, PMID=m["PMID"], 期刊=m["期刊"], 均值=m["均值"],
                            候选n=m["候选n"], 配对方式=m["配对方式"], rater1=("是" if r1b == "yes" else "否"),
                            rater2=("是" if v2 == "yes" else "否"),
                            provenance_hit=m.get("provenance_hit", ""), 备注=r[nc_] or ""))

def kappa(p):
    n = len(p)
    if not n: return None, 0, 0
    po = sum(1 for a, b, *_ in p if a == b) / n
    cats = sorted({x[0] for x in p} | {x[1] for x in p})
    pe = sum((sum(1 for a, b, *_ in p if a == c)/n)*(sum(1 for a, b, *_ in p if b == c)/n) for c in cats)
    return (None if abs(1-pe) < 1e-12 else (po-pe)/(1-pe)), n, po
def boot(p, B=10000, seed=31):
    rng = random.Random(seed); out = []
    for _ in range(B):
        s = [p[rng.randrange(len(p))] for _ in p]
        k, _, _ = kappa(s)
        if k is not None: out.append(k)
    out.sort(); return out[int(.025*len(out))], out[int(.975*len(out))]

k, n, po = kappa(pairs)
res = {"rows_received": len(rec), "unmatched": unmatched, "labelled_comparable": n,
       "agreement": round(po, 4) if n else None,
       "kappa": round(k, 4) if k is not None else None,
       "layers": {l: dict(c) for l, c in lay_stat.items()}}
if n:
    lo, hi = boot(pairs); res["kappa_ci95"] = [round(lo, 4), round(hi, 4)]
    res["confusion"] = {f"r1_{a}__r2_{b}": c for (a, b), c in
                        sorted(collections.Counter((a, b) for a, b, *_ in pairs).items())}
    res["prereg_verdict"] = ("SUPPORTED" if (k is not None and k >= 0.61 and lo >= 0.40)
                             else "MODERATE" if (k is not None and k >= 0.41) else "DOWNGRADE")

# pooled precision back-out (recompute P-layer membership from provenance_hit, per protocol)
kP = sum(1 for a, b, lay, rid, m in pairs if m.get("provenance_hit") and b == "no")
P_tot = sum(1 for m in key.values() if m.get("provenance_hit"))
A2_rows = [x for x in pairs if x[2] == "A2"]
a2_no = sum(1 for a, b, *_ in A2_rows if b == "no")
alpha_A2 = a2_no / len(A2_rows) if A2_rows else None
k_B2 = sum(1 for a, b, lay, rid, m in pairs if lay == "B2" and b == "yes")
if alpha_A2 is not None:
    errors = 4 + kP + alpha_A2 * (492 - 45)
    prec = (550 - errors) / 611
    res["precision_pooled"] = {
        "batch1_A_flips": 4, "P_layer_flips_census": kP, "P_layer_total": P_tot,
        "A2_rate_no": round(alpha_A2, 4), "A2_extrapolated_errors": round(alpha_A2 * (492 - 45), 2),
        "B2_flips_census": k_B2, "errors_total": round(errors, 2),
        "precision": round(prec, 4),
        "note": "B 层(61) 与 P 层已普查覆盖；仅 A2/C2 含抽样外推。若 precision 显著低于 0.90，须下调论文 headline。"}

# behavioural independence hints
res["behaviour"] = {
    "rate_no": round(sum(1 for a, b, *_ in pairs if b == "no") / n, 4) if n else None,
    "uncertain_used": sum(1 for l, c in lay_stat.items() for kk, v in c.items() if kk == "r2_unc" for _ in [1]),
    "actual_n_given_in_notes": sum(1 for r in rec if re.search(r"\d+", (r[nc_] or ""))),
    "vartype_tagged_in_notes": sum(1 for r in rec if any(t in (r[nc_] or "") for t in ("连续", "整数", "评分", "计数")))}

if dis:
    with io.open(DIS, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dis[0].keys())); w.writeheader()
        for d in dis: w.writerow(d)
res["n_disagreements"] = len(dis)
json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for line in [f"comparable rows: {n} | agreement: {res['agreement']} | kappa: {res['kappa']} (CI {res.get('kappa_ci95')})",
             f"prereg verdict: {res.get('prereg_verdict')}",
             f"P-layer flips (census): {kP}/{P_tot} | A2 no-rate: {round(alpha_A2,3) if alpha_A2 is not None else None} | B2 flips: {k_B2}/16",
             f"pooled precision: {res.get('precision_pooled',{}).get('precision')}",
             f"layers: {res['layers']}"]:
    try: print(line)
    except UnicodeEncodeError: print(line.encode("ascii", "replace").decode("ascii"))
print("wrote", OUT)

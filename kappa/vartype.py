# -*- coding: utf-8 -*-
"""
Variable-type stratification using rater-2's HUMAN annotation (replaces the earlier
keyword-based "integer-only" sensitivity analysis, which was a guess).

Scope: the 120 sampled rows. Among rows where rater-2 judged the n correct (Q1=是),
compare GRIM incompatibility (Q2=不能) by variable type and by retracted/clean group.
"""
import csv, io, json, collections, math, random

R2 = r"D:\SFRA\kappa\双评_回收表_rater2.csv"
MAPF = r"D:\SFRA\kappa\内部_双评映射表_请勿发给第二人.csv"
OUT = r"D:\SFRA\data\vartype_stratification.json"

mp = {r["编号"]: r for r in csv.DictReader(io.open(MAPF, encoding="utf-8-sig"))}
rows = list(csv.DictReader(io.open(R2, encoding="utf-8-sig")))
cols = list(rows[0].keys()); cid = cols[0]
q1c = [c for c in cols if c.startswith("Q1")][0]; q2c = [c for c in cols if c.startswith("Q2")][0]
vt = [c for c in cols if c.startswith("变量类型")][0]

use = []
for r in rows:
    m = mp[r[cid].strip()]
    if (r[q1c] or "").strip() != "是": continue          # only rows with a trusted n
    g2 = (r[q2c] or "").strip()
    if g2 not in ("能", "不能"): continue
    use.append(dict(rid=r[cid].strip(), vt=r[vt].strip(), incompat=(g2 == "不能"),
                    group=m["组别_rater1"], pmid=m["PMID"], journal=m["期刊"]))
print("rows with trusted n AND a Q2 verdict:", len(use))

def rate(sel): return sum(1 for x in sel if x["incompat"]) / len(sel) if sel else None
byvt = collections.defaultdict(list)
for x in use: byvt[x["vt"]].append(x)
res = {"n_rows": len(use), "by_variable_type": {}}
for k, v in sorted(byvt.items(), key=lambda y: -len(y[1])):
    gp = collections.Counter(x["group"] for x in v)
    res["by_variable_type"][k] = {
        "n": len(v), "incompat_rate": round(rate(v), 4),
        "by_group": {g: round(rate([x for x in v if x["group"] == g]), 4) if sum(1 for x in v if x["group"] == g) else None
                     for g in gp},
        "group_ns": dict(gp)}
    print(f"  {k:11s} n={len(v):3d} incompat={rate(v):.3f}  groups={dict(gp)}")

INT = [x for x in use if x["vt"] == "integer"]
CON = [x for x in use if x["vt"] == "continuous"]
res["integer_vs_continuous"] = {
    "integer_n": len(INT), "integer_incompat": round(rate(INT), 4),
    "continuous_n": len(CON), "continuous_incompat": round(rate(CON), 4),
    "integer_retracted_incompat": round(rate([x for x in INT if x["group"] == "撤稿"]), 4),
    "integer_clean_incompat": round(rate([x for x in INT if x["group"] == "正常"]), 4),
}
print("\ninteger subset incompat:", res["integer_vs_continuous"]["integer_incompat"])
print("continuous subset incompat:", res["integer_vs_continuous"]["continuous_incompat"])
print("integer-only retracted vs clean:", res["integer_vs_continuous"]["integer_retracted_incompat"],
      "vs", res["integer_vs_continuous"]["integer_clean_incompat"])

# paper-level AUC restricted to integer variables (small but honest)
def strat_auc(papers):
    idx = collections.defaultdict(list)
    for p in papers: idx[p["journal"]].append(p)
    num = den = 0.0
    for j, ps in idx.items():
        pos = [p["score"] for p in ps if p["label"] == "撤稿"]; neg = [p["score"] for p in ps if p["label"] == "正常"]
        if not pos or not neg: continue
        for a in pos:
            for bq in neg:
                num += 1.0 if a > bq else (0.5 if a == bq else 0.0); den += 1
    return (num/den if den else None), int(den)

papers = collections.defaultdict(lambda: dict(v=[], label=None, journal=None))
for x in use:
    if x["vt"] != "integer": continue
    p = papers[x["rid"][:0] + x["pmid"]]
    p["v"].append(1 if x["incompat"] else 0); p["label"] = x["group"]; p["journal"] = x["journal"]
pl = [dict(score=sum(v["v"])/len(v["v"]), label=v["label"], journal=v["journal"]) for v in papers.values()]
auc, pairs = strat_auc(pl)
res["integer_only_paper_auc"] = None if auc is None else round(auc, 4)
res["integer_only_pairs"] = pairs
res["integer_only_papers"] = len(pl)
print(f"\npaper-level incompat AUC restricted to INTEGER variables: {auc} (pairs={pairs}, papers={len(pl)})")
res["caveat"] = "样本仅来自 120 行抽样，integer 子集 n=%d、可分层论文 %d 篇；此分层为人工标注，优于此前关键词猜测，但统计功效仍低，不足以改变 KILL=FAIL 的结论方向。" % (len(INT), len(pl))
json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote vartype_stratification.json")

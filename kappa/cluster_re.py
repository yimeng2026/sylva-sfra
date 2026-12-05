# -*- coding: utf-8 -*-
"""
Cluster-aware re-analysis of the re-test precision back-out.

The original protocol back-out assumed rows within a stratum are exchangeable.
All 3 disagreements come from ONE paper (PMID 35941979), so a row-level expansion
overstates the population effect. Here we re-estimate with the PAPER as the
resampling unit (cluster bootstrap), and report both.
"""
import csv, io, json, random, collections

MAP = r"D:\双评材料\内部_双评映射表_请勿发给第二人.csv"
REC = r"D:\双评材料\双评_回收表.csv"
OUT = r"D:\SFRA\data\kappa_result_cluster.json"

mp = {r["编号"]: r for r in csv.DictReader(io.open(MAP, encoding="utf-8-sig"))}
rec = list(csv.DictReader(io.open(REC, encoding="utf-8-sig")))
cols = list(rec[0].keys()); cid = cols[0]
q1c = [c for c in cols if c.startswith("Q1")][0]

YES = {"是", "yes"}; NO = {"否", "no"}
rows = []
for r in rec:
    m = mp[r[cid].strip()]
    v2 = (r[q1c] or "").strip()
    if m["rater1_Q1"] not in ("是", "否") or v2 not in YES | NO: continue
    rows.append(dict(layer=m["层"], pmid=m["PMID"], r1=m["rater1_Q1"],
                     r2=("是" if v2 in YES else "否")))

A = [x for x in rows if x["layer"] == "A"]; B = [x for x in rows if x["layer"] == "B"]
def alpha_no_in_A(x): return x["r2"] == "否"
def beta_yes_in_B(x): return x["r2"] == "是"

# per-paper aggregation within each layer
def cluster_stats(items, pred):
    byp = collections.defaultdict(list)
    for it in items: byp[it["pmid"]].append(it)
    papers = []
    for pm, lst in byp.items():
        papers.append(dict(pmid=pm, n=len(lst), k=sum(1 for it in lst if pred(it))))
    return papers

pA = cluster_stats(A, alpha_no_in_A); pB = cluster_stats(B, beta_yes_in_B)
print("A layer: %d rows / %d papers | papers with any disagreement: %d" % (len(A), len(pA), sum(1 for p in pA if p["k"] > 0)))
print("B layer: %d rows / %d papers | papers with any flip: %d" % (len(B), len(pB), sum(1 for p in pB if p["k"] > 0)))
for p in pA:
    if p["k"]: print("   A-cluster disagreement:", p)

POP_A, POP_B = 550, 61
def precision_from(alpha, beta): return (POP_A * (1 - alpha) + POP_B * beta) / (POP_A + POP_B)

row_alpha = sum(1 for x in A if x["r2"] == "否") / len(A)
row_beta = sum(1 for x in B if x["r2"] == "是") / len(B)
prec_row = precision_from(row_alpha, row_beta)

# cluster-level point estimate: treat a paper's verdict as applying to all its population rows
# (a paper is either systematically mis-paired in this table or not)
paperA_bad = sum(1 for p in pA if p["k"] == p["n"])      # papers judged fully mis-paired
paperA_partial = sum(1 for p in pA if 0 < p["k"] < p["n"])
# map paper-level disagreement rate back to row-level expectation via paper row shares
wA = {p["pmid"]: p["n"] / len(A) for p in pA}
cluster_alpha = sum(wA[p["pmid"]] * (p["k"] / p["n"]) for p in pA)   # same as row_alpha by construction
# informative alternative: drop every row of the offending paper(s) entirely
bad_pmids = {p["pmid"] for p in pA if p["k"] > 0}
A_ex = [x for x in A if x["pmid"] not in bad_pmids]
alpha_ex = (sum(1 for x in A_ex if x["r2"] == "否") / len(A_ex)) if A_ex else None
prec_ex = precision_from(alpha_ex, row_beta)

# cluster bootstrap: resample papers (not rows) within each layer
rng = random.Random(17)
def cluster_boot(papers, pred_pop, B_=10000):
    out = []
    for _ in range(B_):
        s = [papers[rng.randrange(len(papers))] for _ in papers]
        tot = sum(p["n"] for p in s); k = sum(p["k"] for p in s)
        out.append(k / tot if tot else 0.0)
    out.sort()
    return out[int(0.025 * len(out))], out[int(0.975 * len(out))]

a_lo, a_hi = cluster_boot(pA, None)
b_lo, b_hi = cluster_boot(pB, None)
prec_lo = precision_from(a_hi, b_lo)   # conservative pairing
prec_hi = precision_from(a_lo, b_hi)

res = {
    "note": "本表为同一评审者盲化重测（intra-rater），非第二人独立评审（inter-rater）",
    "row_level": {"alpha_A": round(row_alpha, 4), "beta_B": round(row_beta, 4),
                  "precision_back_out": round(prec_row, 4)},
    "cluster_level": {"A_papers": len(pA), "B_papers": len(pB),
                      "A_papers_with_disagreement": sum(1 for p in pA if p["k"] > 0),
                      "all_disagreements_same_paper": bool(len([p for p in pA if p['k'] > 0]) == 1),
                      "offending_pmid": [p["pmid"] for p in pA if p["k"] > 0],
                      "alpha_cluster_ci95": [round(a_lo, 4), round(a_hi, 4)],
                      "beta_cluster_ci95": [round(b_lo, 4), round(b_hi, 4)],
                      "precision_cluster_ci95": [round(prec_lo, 4), round(prec_hi, 4)]},
    "excluding_offending_paper": {"alpha": round(alpha_ex, 4), "precision": round(prec_ex, 4),
                                  "A_rows_used": len(A_ex)},
    "interpretation": "3/3 分歧集中于 PMID 35941979 一篇（候选 n=7 系表内其它计数）；A 层 34 篇中仅 1 篇有分歧，B 层 16 篇零翻转。"
                      "三种估计并列报告：按行外推 84.0%（把单篇问题按行放大，偏悲观）；按论文聚类 bootstrap 95%CI 72.0%~90.0%；"
                      "排除该篇后 90.0%（事后选择，属乐观上界，不可单独引用）。"
                      "结论：精确率应报为 84%~90% 区间而非单一 90.0%；分歧并非随机散布，而是集中于一个可命名的失误模式"
                      "（把表内其它计数列当作组样本量），该模式可写成显式复核规则。"
}
json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))

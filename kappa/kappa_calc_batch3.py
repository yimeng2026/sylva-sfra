# -*- coding: utf-8 -*-
"""
Batch-3 analysis: does an attested-n cell's SOURCE really denote that mean's group size?

Core questions:
  (1) source-semantics precision: for the n the fixed extractor read from a column header /
      row label / caption, a human confirms it is the sample size of the group the mean
      belongs to (not an event count, not a total, not a time point).
  (2) arithmetic agreement: reviewer's Q2 vs program recomputation of GRIM.
  (3) discriminative power on the source-verified subset: within-journal stratified AUC,
      permutation test, pre-registered KILL.

Comparison baseline: v1's human-verified precision = 84.3% (PIPELINE_RERUN_REPORT).
"""
import csv, io, os, re, json, random, collections, statistics, sys

KAP = r"D:\SFRA\kappa"
D = r"D:\SFRA\data"
RECV = os.path.join(KAP, "第三批_回收表.csv")
KEY = os.path.join(KAP, "内部_第三批映射表_勿发评审者.csv")
BLANK = os.path.join(KAP, "第三批_待勾表.csv")
OUT = os.path.join(D, "batch3_dryrun_result.json" if not os.path.exists(RECV) else "batch3_result.json")

# ---- load ----
key = list(csv.DictReader(io.open(KEY, encoding="utf-8-sig")))
kmap = {r["编号"]: r for r in key}
pmid_jr = {m["原pmid"]: m.get("期刊", "?") for m in key}
pmid_lab = {m["原pmid"]: m.get("组别", "?") for m in key}

if not os.path.exists(RECV):
    print(f"[DRY-RUN] 回收表不存在，用待勾表验证脚本: {RECV}")
    src = BLANK
else:
    src = RECV

recv = list(csv.DictReader(io.open(src, encoding="utf-8-sig")))
cols = list(recv[0].keys())
idc = cols[0]
q1c = [c for c in cols if c.startswith("Q1")][0]
q2c = [c for c in cols if c.startswith("Q2")][0]
notec = [c for c in cols if c.startswith("备注")][0]
srcc = [c for c in cols if "出处" in c][0]
methc = [c for c in cols if "出处类型" in c][0] if any("出处类型" in c for c in cols) else None

YES = {"是", "yes"}; NO = {"否", "no"}; UNC = {"不确定", "unc", "?"}
def norm(v):
    s = re.sub(r"\s+", "", (v or ""))
    if s in YES: return "yes"
    if s in NO: return "no"
    if s in UNC: return "unc"
    return ""

print(f"rows: {len(recv)}  source: {os.path.basename(src)}")

# ---- (1) source-semantics precision ----
by_src = collections.defaultdict(collections.Counter)
mismatch = []
for r in recv:
    rid = r[idc].strip()
    q1 = norm(r[q1c])
    by_src[r[methc] if methc else "?"][q1 or "blank"] += 1
    if q1 == "no":
        mismatch.append(dict(rid=rid, method=r[methc] if methc else "?",
                             source=r[srcc], note=r[notec]))
print("\n=== (1) source-is-group-size, by n-source ===")
overall = collections.Counter()
for meth, c in sorted(by_src.items()):
    tot = sum(c.values())
    overall.update(c)
    print(f"  {meth:18s} n={tot:3d}  yes {c['yes']:3d} ({c['yes']/max(tot,1):.1%}) "
          f"no {c['no']:3d}  unc {c['unc']:3d}  blank {c['blank']:3d}")
tot_all = sum(overall.values())
print(f"  TOTAL source-is-group-size: {overall['yes']}/{tot_all} = "
      f"{overall['yes']/max(tot_all,1):.1%}  (blank/unfilled: {overall['blank']})")

# ---- (2) arithmetic agreement: reviewer Q2 vs program recomputation ----
agree_q2 = tot_q2 = 0
for r in recv:
    rid = r[idc].strip(); m = kmap.get(rid)
    if not m: continue
    q2 = norm(r[q2c])
    if not q2: continue
    tot_q2 += 1
    mean = float(m["均值"]); n = int(m["n"]); dec = int(m["小数位"])
    from grim import grim_pass
    prog = grim_pass(mean, n, decimals=dec)
    expected = "no" if prog is False else ("yes" if prog is True else None)
    if expected and expected == q2: agree_q2 += 1
    elif expected: mismatch.append(dict(rid=rid, kind="q2_mismatch", reviewer=q2, program=expected))
print(f"\n=== (2) Q2 vs program: {agree_q2}/{tot_q2} agree ===")

# ---- (3) discriminative power on source-verified subset ----
# only cells whose source was CONFIRMED as the group size enter the flag set
verified = []
for r in recv:
    rid = r[idc].strip(); m = kmap.get(rid)
    if not m: continue
    if norm(r[q1c]) != "yes": continue
    verified.append((m["原pmid"], float(m["均值"]), int(m["n"]), int(m["小数位"])))
print(f"\n=== (3) source-verified cells: {len(verified)} ===")

pm_rate = collections.defaultdict(list)
for pmid, mean, n, dec in verified:
    from grim import grim_pass
    ok = grim_pass(mean, n, decimals=dec)
    pm_rate[pmid].append(1 if ok is False else 0)
papers = {p: sum(v) / len(v) for p, v in pm_rate.items() if len(v) >= 2}
print(f"papers scorable (>=2 verified cells): {len(papers)}")

def auc_within(pl):
    bystr = collections.defaultdict(lambda: ([], []))
    for p, rate in pl:
        j = pmid_jr.get(p, "?")
        g = pmid_lab.get(p, "?")
        bystr[j][0 if g == "clean" else 1].append(rate)
    num = den = 0.0
    for j, (neg, pos) in bystr.items():
        if not pos or not neg: continue
        for a in pos:
            for b in neg:
                num += 1.0 if a > b else (0.5 if a == b else 0.0); den += 1
    return (num / den if den else None), int(den)

pl = list(papers.items())
obs, pairs = auc_within(pl)
print(f"within-journal pairs: {pairs}")

obs_v = pval = None
kill = "INSUFFICIENT"
if pairs > 0:
    rng = random.Random(20261209)
    base = [r for _, r in pl]
    null = []
    for _ in range(5000):
        sh = base[:]
        for j in {pmid_jr.get(p, "?") for p, _ in pl}:
            ii = [i for i, (p, _) in enumerate(pl) if pmid_jr.get(p, "?") == j]
            vals = [base[i] for i in ii]; rng.shuffle(vals)
            for i, v in zip(ii, vals): sh[i] = v
        a, _ = auc_within(list(zip([p for p, _ in pl], sh)))
        if a is not None: null.append(a)
    null.sort()
    obs_v, _ = obs, pairs
    pval = min((sum(1 for x in null if x >= obs) + 1) / (len(null) + 1), 1.0)
    kill = "PASS" if (obs - 0.5 > 0.10 and pval < 0.05) else "FAIL"
    print(f"source-verified AUC = {obs:.3f} (diff {obs-0.5:+.3f}) perm_p = {pval:.4f} KILL = {kill}")
    print(f"  null 95% band [{null[int(0.025*len(null))]:.3f}, {null[int(0.975*len(null))]:.3f}]")
else:
    print("  无可比较分层（dry-run 或样本不足），KILL 不判定")

res = {
 "dry_run": not os.path.exists(RECV),
 "rows": len(recv),
 "source_is_group_size": dict(overall),
 "source_is_group_size_rate": round(overall["yes"] / max(tot_all, 1), 4),
 "q2_program_agreement": f"{agree_q2}/{tot_q2}",
 "mismatches": mismatch[:20],
 "source_verified_cells": len(verified),
 "scorable_papers": len(papers),
 "within_journal_auc": round(obs, 4) if obs is not None else None,
 "permutation_p": round(pval, 4) if pval is not None else None,
 "KILL": kill,
 "compare_v1_precision": 0.843,
 "note": "第三批金标=出处含义是否真为该组样本量；v2 的 n 来源正确率与人工核对后精确率一并报告",
}
json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\nwrote {OUT}")

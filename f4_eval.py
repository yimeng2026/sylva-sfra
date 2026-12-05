# -*- coding: utf-8 -*-
"""
SFRA F4 — GRIMMER applied to the human-verified row set.

Exclusion rule (defensible, not hand-picked):
  rows with verdict=0 AND GRIM auto-flag=impossible  == the 61 rows the human review
  judged FALSE FLAGS because n was mis-paired -> their n is known wrong -> excluded.
Remaining rows (816) have a human-trusted n.

Only "informative" rows (tolerance band width < 1.0; also reported at <0.5) can carry
signal, per f4_verify.py. Statistics are computed on that subset and the vacuous share
is reported as the headline applicability limit.

Outputs per-paper GRIMMER incompatibility rate -> stratified (within-journal) AUC,
permutation p, KILL verdict, and the incremental detection over GRIM.
"""
import csv, io, os, math, json, random, collections, sys
sys.path.insert(0, r"D:\SFRA")
from grimmer import grimmer_compatible, decimals
from f4_verify import tol_of, band_width

CSV = r"D:\SFRA\data\checked_checklist_final.csv"
OUTD = r"D:\SFRA\data"

rows = list(csv.DictReader(io.open(CSV, encoding="utf-8-sig")))
cols = list(rows[0].keys())
# 0 编号 1 PMID 2 期刊 3 组别 4 均值 5 小数位 6 n 7 配对方式 8 GRIM自动 9 原文片段 10 所在行 11 人工核对
GROUP_P = None
vals = collections.Counter(r[cols[3]].strip() for r in rows)
for k in vals:
    if vals[k] > vals.get(GROUP_P or "", 0):
        pass
# determine which group label is "retracted/problematic": the one with more verdict=1
gp = collections.defaultdict(lambda: [0, 0])
for r in rows:
    g = r[cols[3]].strip()
    gp[g][0] += 1
    if r[cols[11]].strip() == "1":
        gp[g][1] += 1
print("groups:", {k: f"rows={v[0]} trueflags={v[1]}" for k, v in gp.items()})
PROB = max(gp, key=lambda k: gp[k][1] / max(gp[k][0], 1))
CLEAN = [k for k in gp if k != PROB][0]
print(f"problematic group = {PROB!r}, clean group = {CLEAN!r}")

sd_pat = __import__("re").compile(r"(\d+\.\d+)\s*(?:±|\+/-|\+-)\s*(\d+\.\d+)")
recs = []
excl = collections.Counter()
for r in rows:
    try:
        M = float(r[cols[4]]); n = int(float(r[cols[6]]))
    except Exception:
        excl["unparsable"] += 1; continue
    dm = int(float(r[cols[5]])) if r[cols[5]].strip().lstrip("-").isdigit() else decimals(r[cols[4]])
    txt = (r[cols[9]] or "") + " || " + (r[cols[10]] or "")
    S = None
    for a, b in sd_pat.findall(txt):
        if abs(float(a) - M) < 5e-9:
            S = float(b); break
    if S is None or S <= 0:
        excl["no_sd"] += 1; continue
    ds = decimals(("%g" % S) if S == int(S) else str(S))
    grim_flag = r[cols[8]].strip()
    verdict = r[cols[11]].strip()
    is_flag = ("通" not in grim_flag)          # "可能(通过)" contains 通
    trusted_n = not (verdict == "0" and is_flag)   # exclude the 61 known mis-paired rows
    if not trusted_n:
        excl["mis_paired_n"] += 1; continue
    gm = grimmer_compatible(M, S, n, dm, ds)
    w = band_width(M, S, n, dm, ds)
    recs.append(dict(no=int(r[cols[0]]), pmid=r[cols[1]].strip(), journal=r[cols[2]].strip(),
                     group=r[cols[3]].strip(), mean=M, sd=S, n=n, dm=dm, ds=ds,
                     grim_flag=is_flag, verdict=verdict, gm=gm, band=w,
                     informative=w < 1.0, strong=w < 0.5))
print("excluded:", dict(excl), "| kept rows:", len(recs))

def rate(sel):
    v = [x for x in sel if x["gm"] is not None]
    if not v: return None, 0
    return sum(1 for x in v if x["gm"] is False) / len(v), len(v)

for tag, pred in [("ALL kept", lambda x: True),
                  ("informative band<1.0", lambda x: x["informative"]),
                  ("strong band<0.5", lambda x: x["strong"])]:
    p, np_ = rate([x for x in recs if x["group"] == PROB and pred(x)])
    c, nc_ = rate([x for x in recs if x["group"] == CLEAN and pred(x)])
    print(f"[{tag}] GRIMMER incompat: problematic {p if p is None else round(p,3)} (n={np_}) | clean {c if c is None else round(c,3)} (n={nc_})")

# incremental detection over GRIM on informative rows
inc = [x for x in recs if x["informative"] and not x["grim_flag"] and x["gm"] is False]
print(f"rows GRIM passed but GRIMMER flags (informative only): {len(inc)}")
agree = [x for x in recs if x["informative"] and x["grim_flag"] and x["gm"] is False]
print(f"rows both flag: {len(agree)}")

# ---- paper-level stratified AUC + permutation test (within-journal) ----
def auc(y, s):
    pos = [x for x, t in zip(s, y) if t == 1]; neg = [x for x, t in zip(s, y) if t == 0]
    if not pos or not neg: return None
    num = sum((1.0 if p > q else 0.5 if p == q else 0.0) for p in pos for q in neg)
    return num / (len(pos) * len(neg))

papers = collections.defaultdict(lambda: dict(gm=[], grim=[], journal=None, group=None))
for x in recs:
    if not x["informative"] or x["gm"] is None: continue
    p = papers[x["pmid"]]
    p["gm"].append(0 if x["gm"] else 1)          # incompatible=1 (higher risk)
    p["grim"].append(1 if x["grim_flag"] else 0)
    p["journal"] = x["journal"]; p["group"] = x["group"]
feat = {k: (sum(v["gm"]) / len(v["gm"])) for k, v in papers.items()}
g1 = feat
y = [1 if papers[k]["group"] == PROB else 0 for k in feat]
jr = [papers[k]["journal"] for k in feat]
keys = list(feat)

def strat_auc(labels, scores, strata):
    groups = collections.defaultdict(lambda: ([], []))
    for k, l, s, st in zip(labels, scores, strata, [papers[x]["journal"] for x in keys] if labels is y else strata):
        pass
    return None

# stratified AUC: accumulate concordance within journal
def strat_auc_calc(keys_, scores, labels, strata):
    idx = collections.defaultdict(list)
    for k, s, l, st in zip(keys_, scores, labels, strata):
        idx[st].append((s, l))
    num = den = 0.0
    for st, v in idx.items():
        pos = [s for s, l in v if l == 1]; neg = [s for s, l in v if l == 0]
        if not pos or not neg: continue
        for p in pos:
            for q in neg:
                num += 1.0 if p > q else (0.5 if p == q else 0.0)
                den += 1
    return (num / den if den else None), int(den)

scores = [feat[k] for k in keys]
labels = [1 if papers[k]["group"] == PROB else 0 for k in keys]
strata = [papers[k]["journal"] for k in keys]
print("papers used (informative rows only):", len(keys), "| problematic:", sum(labels))

res = {}
for name, sc in [("GRIMMER", scores),
                 ("GRIM", [sum(papers[k]["grim"]) / len(papers[k]["grim"]) for k in keys])]:
    a, pairs = strat_auc_calc(keys, sc, labels, strata)
    rng = random.Random(7)
    obs = a
    null = []
    for _ in range(4000):
        sh = sc[:]; 
        # permute within strata
        byst = collections.defaultdict(list)
        for i, st in enumerate(strata): byst[st].append(i)
        for st, ii in byst.items():
            vals_ = [sc[i] for i in ii]; rng.shuffle(vals_)
            for i, v in zip(ii, vals_): sh[i] = v
        aa, _ = strat_auc_calc(keys, sh, labels, strata)
        if aa is not None: null.append(aa)
    p = (sum(1 for x in null if x >= obs) + 1) / (len(null) + 1) if null else None
    res[name] = dict(auc=None if obs is None else round(obs, 4), perm_p=None if p is None else round(min(p, 1.0), 4),
                     comparable_pairs=pairs)
    print(f"[within-journal] {name}: AUC={obs if obs is None else round(obs,3)} perm_p={p if p is None else round(p,4)} (pairs={pairs})")

kill = (res["GRIMMER"]["auc"] is not None and res["GRIMMER"]["auc"] > 0.5
        and res["GRIMMER"]["perm_p"] is not None and res["GRIMMER"]["perm_p"] < 0.05)
res["KILL"] = "PASS" if kill else "FAIL"
res["applicability"] = dict(
    kept_rows=len(recs),
    informative_rows=sum(1 for x in recs if x["informative"]),
    vacuous_rows=sum(1 for x in recs if not x["informative"]),
    informative_share=round(sum(1 for x in recs if x["informative"]) / len(recs), 4),
)
res["incremental_vs_grim"] = dict(grimmer_only_flags=len(inc), both_flags=len(agree))
res["excluded"] = dict(excl)
with io.open(os.path.join(OUTD, "f4_result.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("KILL:", res["KILL"], "| applicability:", res["applicability"])
print("written f4_result.json")

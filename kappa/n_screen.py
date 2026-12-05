# -*- coding: utf-8 -*-
"""
Systematic screen for the extraction defect found by adjudication:
  candidate n may actually be (a) the integer part of a neighbouring SD, or
  (b) the integer part of another mean in the same row, or
  (c) a number that never appears as an attested group size in the context.

Applied to all 877 human-verified rows, cross-tabulated against rater-1's verdict,
to bound how much of the 550 "true flags" could rest on a mis-extracted n.
"""
import csv, io, re, collections, json

CSVF = r"D:\SFRA\data\checked_checklist_final.csv"
OUT = r"D:\SFRA\data\n_extraction_defect_screen.json"

rows = list(csv.DictReader(io.open(CSVF, encoding="utf-8-sig")))
cols = list(rows[0].keys())
# 0 编号 1 PMID 2 期刊 3 组别 4 均值 5 小数位 6 n 7 配对方式 8 GRIM自动 9 原文片段 10 所在行 11 verdict
PAIR = re.compile(r"(\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")
ATTEST = re.compile(r"(?:n|N)\s*[=:]?\s*\(?(\d{1,4})\)?")

def ints_in(txt):
    return [int(float(x)) for x in re.findall(r"\d+(?:\.\d+)?", txt)]

stat = collections.Counter()
per_verdict = collections.defaultdict(collections.Counter)
examples = collections.defaultdict(list)
out_rows = []
for r in rows:
    try:
        M = float(r[cols[4]]); n = int(float(r[cols[6]]))
    except Exception:
        continue
    ctx = (r[cols[9]] or "") + " || " + (r[cols[10]] or "")
    pairs = PAIR.findall(ctx)
    sd_ints = {int(float(sd)) for _, sd in pairs if float(sd) != n}
    mean_ints = {int(float(mm)) for mm, _ in pairs if abs(float(mm) - M) > 1e-9}
    attested = {int(x) for x in ATTEST.findall(ctx)}
    flags = []
    if n in sd_ints: flags.append("n==int(SD of neighbour)")
    if n in mean_ints: flags.append("n==int(another mean)")
    if n not in attested: flags.append("n not attested as group size")
    v = r[cols[11]].strip()
    key = "true_flag" if v == "1" else "false_flag"
    per_verdict[key].update(flags or ["clean"])
    per_verdict[key]["TOTAL"] += 1
    stat.update(flags or ["clean"])
    if flags and len(examples[flags[0]]) < 3:
        examples[flags[0]].append(dict(no=r[cols[0]], pmid=r[cols[1]], mean=M, n=n, verdict=v, ctx=ctx[:150]))
    out_rows.append(dict(no=r[cols[0]], verdict=v, flags=";".join(flags)))

res = {
 "all_rows": dict(stat),
 "by_rater1_verdict": {k: dict(v) for k, v in per_verdict.items()},
 "rate_among_true_flags": {
     f: round(per_verdict["true_flag"][f] / per_verdict["true_flag"]["TOTAL"], 4)
     for f in ["n==int(SD of neighbour)", "n==int(another mean)", "n not attested as group size", "clean"]},
 "rate_among_false_flags": {
     f: round(per_verdict["false_flag"][f] / per_verdict["false_flag"]["TOTAL"], 4)
     for f in ["n==int(SD of neighbour)", "n==int(another mean)", "n not attested as group size", "clean"]},
 "examples": {k: v for k, v in examples.items()},
}
json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "examples"}, ensure_ascii=False, indent=1))

# what does this imply for precision? if a true flag rests on a mis-extracted n,
# it is not a valid flag. Compute a conservative lower bound.
tf = per_verdict["true_flag"]["TOTAL"]
bad = tf - per_verdict["true_flag"]["clean"]
print(f"\ntrue flags={tf}; of these {bad} have at least one n-provenance concern "
      f"({bad/tf:.1%}); conservative precision lower bound = {(per_verdict['true_flag']['clean'])/611:.3f}")
json.dump({"conservative_precision_lower_bound": round(per_verdict["true_flag"]["clean"]/611, 4),
           "true_flags_with_n_concern": bad}, io.open(OUT.replace(".json", "_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

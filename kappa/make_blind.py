# -*- coding: utf-8 -*-
"""
Build the BLINDED second-rater package for inter-rater reliability (Cohen's kappa).

Source of truth: D:\SFRA\data\checked_checklist_final.csv  (877 rows, 100% verified by rater 1)
Column positions (encoding-safe):
  0 编号  1 PMID  2 期刊  3 组别(撤稿/正常)  4 均值  5 小数位  6 候选n  7 配对方式
  8 GRIM自动判定  9 原文片段  10 所在行  11 人工核对(rater-1 verdict: 1=真红旗, 0=非真红旗)

Stratified oversampling of the GRIM-flag subset, because the paper's headline number
(precision ~90%) is exactly P(verdict=1 | GRIM flag):
  Layer A = GRIM flag AND rater1 verdict 1  (population 550) -> draw 45
  Layer B = GRIM flag AND rater1 verdict 0  (population  61) -> draw 45   (oversampled, weighted back later)
  Layer C = GRIM pass  (rater1 verdict 0)   (population 266) -> draw 30   (descriptive only; rater1 has no Q1 label here)

Blinding: shuffled order, re-labelled R001..; group label, GRIM auto-decision and
rater-1 verdict are REMOVED from the delivered sheet.
"""
import csv, io, os, random, json, collections

SRC = r"D:\SFRA\data\checked_checklist_final.csv"
OUTD = r"D:\双评材料"
SEED = 20261205
QUOTA = {"A": 45, "B": 45, "C": 30}
POP = {"A": 550, "B": 61, "C": 266}

rows = list(csv.DictReader(io.open(SRC, encoding="utf-8-sig")))
cols = list(rows[0].keys())
def g(r, i): return (r[cols[i]] or "").strip()

def is_flag(r):        # GRIM auto = impossible (flag); "通过" means passed
    return "通" not in g(r, 8)

layers = collections.defaultdict(list)
for r in rows:
    flag, verdict = is_flag(r), g(r, 11)
    lay = "A" if (flag and verdict == "1") else ("B" if (flag and verdict == "0") else "C")
    layers[lay].append(r)

print("layer populations:", {k: len(v) for k, v in layers.items()})
assert len(layers["A"]) == POP["A"] and len(layers["B"]) == POP["B"] and len(layers["C"]) == POP["C"], \
    f"population mismatch vs doc: A={len(layers['A'])} B={len(layers['B'])} C={len(layers['C'])}"

rng = random.Random(SEED)
sample = []
for lay, q in QUOTA.items():
    pool = layers[lay][:]
    rng.shuffle(pool)
    take = min(q, len(pool))
    for r in pool[:take]:
        sample.append((lay, r))
    # balance 撤稿/正常 inside each layer
rng.shuffle(sample)

out_rows, mapping = [], []
for idx, (lay, r) in enumerate(sample, start=1):
    rid = f"R{idx:03d}"
    out_rows.append({
        "编号": rid,
        "PMID": g(r, 1),
        "期刊": g(r, 2),
        "报告均值": g(r, 4),
        "均值小数位": g(r, 5),
        "候选样本量n": g(r, 6),
        "原文表格行(上下文)": g(r, 10) or g(r, 9),
        "原文片段": g(r, 9),
        "全文链接": f"https://www.europepmc.org/article/MED/{g(r,1)}",
        "Q1_该n是否为此均值的组样本量(是/否/不确定)": "",
        "Q2_均值乘n能否为整数(能/不能/不确定)": "",
        "备注": "",
    })
    mapping.append({
        "编号": rid, "原编号": g(r, 0), "层": lay, "PMID": g(r, 1),
        "期刊": g(r, 2), "组别_rater1": g(r, 3), "均值": g(r, 4), "小数位": g(r, 5),
        "候选n": g(r, 6), "GRIM自动": g(r, 8), "rater1_verdict": g(r, 11),
        "rater1_Q1": ("是" if lay == "A" else ("否" if lay == "B" else "")),
    })

def dump(path, data, fields):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for d in data: w.writerow(d)
    print("wrote", path, len(data), "rows")

dump(os.path.join(OUTD, "双评_待勾表_120行.csv"), out_rows, list(out_rows[0].keys()))
dump(os.path.join(OUTD, "内部_双评映射表_请勿发给第二人.csv"), mapping, list(mapping[0].keys()))

with io.open(os.path.join(OUTD, "内部_抽样元数据.json"), "w", encoding="utf-8") as f:
    json.dump({"seed": SEED, "quota": QUOTA, "population": POP,
               "layer_counts_sampled": {k: sum(1 for m in mapping if m["层"] == k) for k in "ABC"},
               "group_mix_in_sample": {k: dict(collections.Counter(m["组别_rater1"] for m in mapping if m["层"] == k)) for k in "ABC"}},
              f, ensure_ascii=False, indent=1)
print("sample layer counts:", collections.Counter(m["层"] for m in mapping))
print("group mix:", {k: dict(collections.Counter(m["组别_rater1"] for m in mapping if m["层"] == k)) for k in "ABC"})

# -*- coding: utf-8 -*-
"""
PRECISION-PURIFICATION TEMPLATE  (reusable)
================================================
Given a HUMAN-reviewed sheet that carries, per row, at least:
   报告均值 / 均值小数位 / 候选样本量n / Q1(出处是否为真组n) / 变量类型(整数|连续|未明) / 真实组n(optional)
this template quantifies how an automatic GRIM red-flag list is purified, layer by layer,
and reports PRECISION at each layer plus the false-positives removed.

Definition of GOLD (a *true* GRIM incompatibility):
   gold = the variable is INTEGER-valued  AND  GRIM fails on the BEST n
          (best n = human '真实组n' if given & integer, else the candidate n).
Everything the auto-pipeline flags but that is NOT gold is a false positive;
this template attributes those FPs to their cause (continuous / unknown-source / wrong-n).

It is deliberately domain-agnostic: feed it any batch, get a funnel.
Run:  python precision_purification_template.py <sheet.csv> [out.json]
"""
import csv, io, os, sys, json, collections

sys.path.insert(0, r"D:\SFRA")
from grim import grim_pass

def num(x):
    try:
        v = float(str(x).strip()); return v if v > 0 else None
    except Exception:
        return None

def col(hdr, *keys):
    for h in hdr:
        if all(k in h for k in keys): return h
    return None

def flag(mean, n, dec):
    """True = GRIM red flag (incompatible). None = unscorable."""
    if mean is None or n is None or dec is None: return None
    try: return grim_pass(mean, int(n), decimals=int(dec)) is False
    except Exception: return None

def analyze(path):
    rows = list(csv.DictReader(io.open(path, encoding="utf-8-sig")))
    if not rows: return {"error": "empty"}
    h = list(rows[0].keys())
    c = dict(rid=h[0], mean=col(h, "报告均值"), dec=col(h, "小数位"),
             ncand=col(h, "候选样本量"), q1=col(h, "Q1"), vt=col(h, "变量类型"),
             tnorm=col(h, "真实组n"))
    funnel = []
    detail = []
    # per-row facts
    R = []
    for x in rows:
        m = num(x[c["mean"]]); d = num(x[c["dec"]]); nc = num(x[c["ncand"]])
        tn = num(x[c["tnorm"]]) if c["tnorm"] else None
        vt = (x[c["vt"]] or "").strip() if c["vt"] else "未明"
        q1 = (x[c["q1"]] or "").strip() if c["q1"] else ""
        best_n = tn if tn is not None else nc
        auto = flag(m, nc, d)        # candidate-n, no type filter  -> the raw pipeline
        gold_n = flag(m, best_n, d)  # recompute on best n
        integer_ok = (vt == "整数")
        source_ok = (q1 == "是")
        gold = bool(integer_ok and (gold_n is True))
        R.append(dict(rid=x[c["rid"]], m=m, d=d, nc=nc, tn=tn, vt=vt, q1=q1,
                      best_n=best_n, auto=auto, gold=gold,
                      gold_on_best=gold_n, source_ok=source_ok))
    def step(name, sel, auto_pred):
        sub = [r for r in R if sel(r)]
        flagged = [r for r in sub if auto_pred(r)]
        tp = sum(1 for r in flagged if r["gold"])
        fp = len(flagged) - tp
        prec = tp / len(flagged) if flagged else None
        funnel.append(dict(stage=name, rows=len(sub), flagged=len(flagged),
                           tp=tp, fp=fp, precision=None if prec is None else round(prec, 3)))
    step("L0 自动原始(候选n·不分变量)", lambda r: True, lambda r: r["auto"])
    step("L1 +变量整数性(剔除连续/未明)", lambda r: r["vt"] == "整数", lambda r: r["auto"])
    step("L2 +用真实n重算", lambda r: r["vt"] == "整数", lambda r: r["gold_on_best"])
    step("L3 +仅来源可靠(Q1=是)", lambda r: r["vt"] == "整数" and r["source_ok"],
         lambda r: r["gold_on_best"])
    # FP attribution at L0
    def cls(r):
        if r["vt"] == "连续": return "连续变量(GRIM不适用→假阳性)"
        if r["vt"] == "未明": return "变量类型未明(无法确认适用)"
        # 整数变量
        if r["gold"]: return "整数·真不相容(GOLD=真红旗)"
        if r["tn"] and r["nc"] and r["tn"] != r["nc"] and r["gold_on_best"] is not True:
            return "整数·n取错(用真实n后即相容→假阳性)"
        if not r["source_ok"]: return "整数·n对仍不相容但出处非组n(来源不可靠)"
        return "整数·其它"
    fp_l0 = [r for r in R if r["auto"]]
    attr = collections.Counter(cls(r) for r in fp_l0)
    # full recompute flip count
    flips = sum(1 for r in R if r["vt"] == "整数" and r["tn"] and r["nc"] and r["tn"] != r["nc"]
                and r["auto"] and r["gold_on_best"] is not True)
    return {"sheet": os.path.basename(path), "n_rows": len(R),
            "var_type_dist": dict(collections.Counter(r["vt"] for r in R)),
            "q1_dist": dict(collections.Counter(r["q1"] for r in R)),
            "true_n_filled": sum(1 for r in R if r["tn"]),
            "funnel": funnel, "l0_flag_attribution": dict(attr),
            "wrong_n_flips_to_compatible": flips,
            "note": ("precision uses GOLD=整数变量且用最佳n仍不相容; "
                     "小样本/低可靠层的精确率仅演示流程，不代表全库")}

def render(res):
    L = ["# GRIM 红旗提纯测算（模板输出）\n",
         f"- 输入表：{res['sheet']}　行数：{res['n_rows']}",
         f"- 变量类型分布：{res['var_type_dist']}　Q1：{res['q1_dist']}　真实n 填写：{res['true_n_filled']}\n",
         "## 提纯漏斗（每层保留的行 → 红旗 → 真红旗/假阳性 → 精确率）",
         "| 阶段 | 候选行 | 红旗 | 真红旗(TP) | 假阳性(FP) | 精确率 |",
         "|---|---:|---:|---:|---:|---:|"]
    for f in res["funnel"]:
        pr = "—" if f["precision"] is None else f"{f['precision']:.1%}"
        L.append(f"| {f['stage']} | {f['rows']} | {f['flagged']} | {f['tp']} | {f['fp']} | {pr} |")
    L += ["\n## L0 假阳性归因", ""]
    for k, v in res["l0_flag_attribution"].items():
        L.append(f"- {k}：{v}")
    L += [f"\n## 用真实 n 纠正后由『不相容→相容』翻出的整数行数：{res['wrong_n_flips_to_compatible']}",
          f"\n> {res['note']}"]
    return "\n".join(L)

if __name__ == "__main__":
    desk = os.path.join(os.environ.get("USERPROFILE", r"C:\Users\一梦"), "Desktop")
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(desk, "人类专业评审_回收表.csv")
    res = analyze(src)
    outj = sys.argv[2] if len(sys.argv) > 2 else r"D:\SFRA\data\precision_purification_70.json"
    json.dump(res, io.open(outj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    md = render(res)
    io.open(r"D:\SFRA\PRECISION_PURIFICATION.md", "w", encoding="utf-8").write(md)
    print(md)
    print("\nwrote", outj, "& D:\\SFRA\\PRECISION_PURIFICATION.md")

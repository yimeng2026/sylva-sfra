# -*- coding: utf-8 -*-
"""
Inter-rater reliability analysis for the SFRA human-verification protocol.

Usage:
    python kappa_calc.py [回收表.csv]
    (default: D:\\双评材料\\双评_回收表.csv)

Produces:
    D:\\SFRA\\data\\kappa_result.json
    D:\\双评材料\\双评_不一致案例.csv
    console summary (written to D:\\双评材料\\kappa_summary.txt to avoid GBK console issues)

Pre-registered interpretation rule (fixed in 内部_双评分析协议.md, applied mechanically):
    binary kappa >= 0.61 and CI lower >= 0.40  -> SUPPORTED (protocol reliable)
    0.41 <= kappa < 0.61                       -> MODERATE (list all disagreements)
    kappa < 0.41                               -> DOWNGRADE rater-1 precision claim
"""
import csv, io, os, sys, json, math, random, collections

MAP = os.environ.get("KAPPA_MAP", r"D:\双评材料\内部_双评映射表_请勿发给第二人.csv")
OUTJ = os.environ.get("KAPPA_OUTJ", r"D:\SFRA\data\kappa_result.json")
OUTD = os.environ.get("KAPPA_OUTD", r"D:\双评材料\双评_不一致案例.csv")
OUTS = os.environ.get("KAPPA_OUTS", r"D:\双评材料\kappa_summary.txt")

YES = {"是", "yes", "y", "true", "1", "√", "对", "正确"}
NO = {"否", "no", "n", "false", "0", "×", "错", "配错"}
UNC = {"不确定", "unc", "uncertain", "?", "u", "拿不准", "无法判断"}


def norm(v):
    s = (v or "").strip().lower()
    if not s: return ""
    if s in YES or any(k in s for k in ("是", "yes")): return "yes"
    if s in NO or any(k in s for k in ("否", "配错", "mis")): return "no"
    if s in UNC or any(k in s for k in ("不确定", "拿不准")): return "unc"
    return "other:" + s


def find_col(fields, *keys):
    for f in fields:
        for k in keys:
            if k in f: return f
    return None


def kappa(pairs):
    """Cohen's kappa over label pairs."""
    n = len(pairs)
    if n == 0: return None, 0
    po = sum(1 for a, b in pairs if a == b) / n
    cats = sorted(set([p[0] for p in pairs] + [p[1] for p in pairs]))
    pe = sum((sum(1 for a, _ in pairs if a == c) / n) * (sum(1 for _, b in pairs if b == c) / n) for c in cats)
    if abs(1 - pe) < 1e-12: return None, n
    return (po - pe) / (1 - pe), n


def ci_boot(pairs, B=10000, seed=5):
    rng = random.Random(seed)
    n = len(pairs)
    vals = []
    for _ in range(B):
        s = [pairs[rng.randrange(n)] for _ in range(n)]
        k, _ = kappa(s)
        if k is not None: vals.append(k)
    if not vals: return (None, None)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals))]


def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - s) / d, (c + s) / d)


def main():
    rec_path = sys.argv[1] if len(sys.argv) > 1 else r"D:\双评材料\双评_回收表.csv"
    log = []
    def pr(s):
        s = str(s)
        log.append(s)
        try:
            print(s)
        except UnicodeEncodeError:
            print(s.encode("ascii", "replace").decode("ascii"))

    if not os.path.exists(rec_path):
        pr(f"[ABORT] 回收表未找到: {rec_path}")
        pr("请让第二评审者填写《双评_待勾表_120行.csv》后另存为 双评_回收表.csv 再运行本脚本。")
        io.open(OUTS, "w", encoding="utf-8").write("\n".join(log)); return 2

    mp = {r["编号"]: r for r in csv.DictReader(io.open(MAP, encoding="utf-8-sig"))}
    rec = list(csv.DictReader(io.open(rec_path, encoding="utf-8-sig")))
    f1 = list(rec[0].keys())
    cid = find_col(f1, "编号") or "编号"
    q1 = find_col(f1, "Q1")
    q2 = find_col(f1, "Q2")
    note = find_col(f1, "备注")
    pr(f"[load] 回收 {len(rec)} 行 | 列: id={cid} Q1={q1} Q2={q2}")

    filled = missing = 0
    pairs3, pairs2, dis = [], [], []
    strat = collections.defaultdict(lambda: [0, 0, 0])   # layer -> [n_rater2_no, n_rater2_yes, n_unc]
    group_r2 = collections.defaultdict(lambda: [0, 0])   # group -> [no, total]
    group_r1 = collections.defaultdict(lambda: [0, 0])
    q2_pairs = []

    for r in rec:
        rid = (r.get(cid) or "").strip()
        m = mp.get(rid)
        if not m: 
            missing += 1; continue
        v2 = norm(r.get(q1))
        if not v2:
            missing += 1
        else:
            filled += 1
        v1 = (m.get("rater1_Q1") or "").strip()
        lay = m.get("层")
        grp = m.get("组别_rater1")
        if v1 in ("是", "否") and v2 in ("yes", "no", "unc"):
            r2b = "no" if v2 == "no" else ("yes" if v2 == "yes" else "unc")
            r1b = "yes" if v1 == "是" else "no"
            pairs3.append((r1b, r2b))
            if v2 != "unc":
                pairs2.append((r1b, r2b))
            # layer stats
            strat[lay][0 if v2 == "no" else (1 if v2 == "yes" else 2)] += 1
            if grp:
                group_r2[grp][1] += 1
                if v2 == "no": group_r2[grp][0] += 1
                if v1 == "否": group_r1[grp][0] += 1
                group_r1[grp][1] += 1
            if r1b != r2b:
                dis.append({"编号": rid, "层": lay, "PMID": m.get("PMID"), "期刊": m.get("期刊"),
                            "rater1_Q1": v1, "rater2_Q1": v2, "候选n": m.get("候选n"),
                            "均值": m.get("均值"), "GRIM自动": m.get("GRIM自动"),
                            "rater1_verdict": m.get("rater1_verdict"), "备注_rater2": (r.get(note) or "")[:200]})
        # Q2 sub-check (only where both have n trusted / comparable)
        if q2:
            a = norm(r.get(q2))
            if a in ("yes", "no") or a.startswith("other"): pass

    pr(f"[coverage] 已填 Q1: {filled}/120 | 缺失或无法对齐: {missing}")
    pr(f"[comparable] 有 rater-1 Q1 标签的行(A+B层): {len(pairs3)}")

    res = {"filled_Q1": filled, "missing": missing, "comparable_rows": len(pairs3)}

    if pairs3:
        po = sum(1 for a, b in pairs3 if a == b) / len(pairs3)
        k3, _ = kappa(pairs3); lo3, hi3 = ci_boot(pairs3)
        k2, _ = kappa(pairs2); lo2, hi2 = ci_boot(pairs2) if pairs2 else (None, None)
        cm = collections.Counter((a, b) for a, b in pairs3)
        res["agreement_rate"] = round(po, 4)
        res["kappa_3class"] = {"kappa": None if k3 is None else round(k3, 4), "ci95": [lo3 and round(lo3,4), hi3 and round(hi3,4)]}
        res["kappa_2class"] = {"n": len(pairs2), "kappa": None if k2 is None else round(k2, 4),
                               "ci95": [lo2 and round(lo2, 4), hi2 and round(hi2, 4)],
                               "confusion": {f"r1_{a}__r2_{b}": c for (a, b), c in sorted(cm.items())}}
        pr(f"[主结果] 原始一致率 = {po:.3f}")
        pr(f"[主结果] 三类 κ = {k3:.3f} (95%CI {lo3:.3f}~{hi3:.3f})")
        pr(f"[主结果] 两类 κ(剔除不确定, n={len(pairs2)}) = {k2:.3f} (95%CI {lo2:.3f}~{hi2:.3f})")

        # pre-registered verdict
        if k2 is None: verdict = "UNDECIDABLE"
        elif k2 >= 0.61 and (lo2 is not None and lo2 >= 0.40): verdict = "SUPPORTED"
        elif k2 >= 0.41: verdict = "MODERATE"
        else: verdict = "DOWNGRADE"
        res["prereg_verdict"] = verdict
        pr(f"[预注册解读] {verdict}")

    # weighted precision back-out
    A = strat.get("A"); B = strat.get("B")
    if A and B:
        na, nb = sum(A), sum(B)
        alpha = A[0] / na if na else None      # rater2 says n mis-paired among rater1 true-flags
        beta = B[1] / nb if nb else None       # rater2 says n correct among rater1 mis-pairs
        if alpha is not None and beta is not None:
            tf2 = 550 * (1 - alpha) + 61 * beta
            prec2 = tf2 / 611
            rng = random.Random(9); bs = []
            for _ in range(4000):
                aa = sum(1 for _ in range(na) if rng.random() < alpha) / na
                bb = sum(1 for _ in range(nb) if rng.random() < beta) / nb
                bs.append((550 * (1 - aa) + 61 * bb) / 611)
            bs.sort()
            wa, wb = wilson(A[0], na); wc, wd = wilson(B[1], nb)
            res["weighted_precision"] = {
                "alpha_rater2_no_within_A": round(alpha, 4), "alpha_wilson95": [round(wa,4), round(wb,4)],
                "beta_rater2_yes_within_B": round(beta, 4), "beta_wilson95": [round(wc,4), round(wd,4)],
                "precision_rater1": 0.900, "precision_rater2_weighted": round(prec2, 4),
                "precision_rater2_ci95": [round(bs[int(0.025*len(bs))], 4), round(bs[int(0.975*len(bs))], 4)],
                "note": "B 层总体仅 61 行、抽样 45 行(73.8%)，回推对该层外推敏感，须并列报告原始层比例"
            }
            pr(f"[加权回推] alpha_hat(A 层 rater2 判否比例) = {alpha:.3f} | beta_hat(B 层 rater2 判是比例) = {beta:.3f}")
            pr(f"[加权回推] 总体精确率 rater-1 0.900 vs rater-2 {prec2:.3f} "
               f"(95%CI {res['weighted_precision']['precision_rater2_ci95'][0]:.3f}~{res['weighted_precision']['precision_rater2_ci95'][1]:.3f})")

    # blinding-validity check
    if group_r1 and group_r2:
        chk = {}
        for g in set(list(group_r1) + list(group_r2)):
            n1, t1 = group_r1.get(g, (0, 0)); n2, t2 = group_r2.get(g, (0, 0))
            chk[g] = {"rater1_no_rate": (round(n1/t1,3) if t1 else None),
                      "rater2_no_rate": (round(n2/t2,3) if t2 else None), "n_r1": t1, "n_r2": t2}
        rates1 = [v["rater1_no_rate"] for v in chk.values() if v["rater1_no_rate"] is not None]
        rates2 = [v["rater2_no_rate"] for v in chk.values() if v["rater2_no_rate"] is not None]
        spread1 = (max(rates1) - min(rates1)) if len(rates1) > 1 else None
        spread2 = (max(rates2) - min(rates2)) if len(rates2) > 1 else None
        res["blinding_check"] = {"per_group": chk, "rater1_group_spread": spread1, "rater2_group_spread": spread2,
                                 "flag": bool(spread1 is not None and spread2 is not None and spread2 > spread1 + 0.15)}
        pr(f"[盲化检查] rater1 组间差 {spread1} vs rater2 组间差 {spread2} -> "
           f"{'⚠ 需标注可能受撤稿信息影响' if res['blinding_check']['flag'] else '未见明显失衡'}")

    if dis:
        with io.open(OUTD, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(dis[0].keys())); w.writeheader()
            for d in dis: w.writerow(d)
        pr(f"[分歧] 导出 {len(dis)} 条 -> {OUTD}")

    os.makedirs(os.path.dirname(OUTJ), exist_ok=True)
    json.dump(res, io.open(OUTJ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pr(f"[done] 结果 -> {OUTJ}")
    io.open(OUTS, "w", encoding="utf-8").write("\n".join(log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

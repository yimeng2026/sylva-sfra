# -*- coding: utf-8 -*-
"""
Enrich the blinded second-rater sheet with TABLE CONTEXT (header rows + neighbours +
column-wise n values), so the reviewer can decide Q1 without opening the full text
for every row. All work is OFFLINE from the local xml_cache.
"""
import csv, io, os, re, json, html

OUTD = r"D:\双评材料"
D = r"D:\SFRA\data"
state = json.load(io.open(os.path.join(D, "fetch_state.json"), encoding="utf-8"))
XC = os.path.join(D, "xml_cache")

def rows_of_table(tbl_html):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tbl_html, re.S | re.I):
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in cells]
        if cells: out.append(cells)
    return out

def tables(xml_text):
    return [rows_of_table(t) for t in re.findall(r"<table-wrap[^>]*>(.*?)</table-wrap>", xml_text, re.S | re.I)]

def find_context(pmid, mean_str, want_row):
    rec = state.get(str(pmid)) or {}
    pmcid = rec.get("pmcid")
    if not pmcid: return None
    p = os.path.join(XC, pmcid + ".xml")
    if not os.path.exists(p): return None
    txt = io.open(p, encoding="utf-8", errors="ignore").read()
    best = None
    for tb in tables(txt):
        for i, row in enumerate(tb):
            joined = " | ".join(row)
            if mean_str in joined and (want_row is None or want_row.split(" | ")[0] in joined):
                hdr = tb[0]
                if len(tb) > 1 and len(tb[0]) and not any(any(ch.isdigit() for ch in c) for c in tb[0]):
                    hdr = tb[0]
                ctx = tb[max(0, min(i, 2) - 0):i + 1] if i <= 2 else tb[:2] + tb[max(0, i - 1):i + 2]
                cand_ns = [c for c in (tb[0] if tb else []) if re.fullmatch(r"[\[\(]?\s*n?\s*[:=]?\s*\d{1,4}\s*[\]\)]?|[Nn]\s*=?\s*\d{1,4}|\d{1,4}", c.strip())]
                return {"pmcid": pmcid, "header": tb[0] if tb else [], "ctx": ctx,
                        "row": row, "col_ns": cand_ns[:8]}
    # fallback: any table whose header contains n-like tokens
    for tb in tables(txt):
        if tb and len(tb) >= 2:
            return {"pmcid": pmcid, "header": tb[0], "ctx": tb[:3], "row": None,
                    "col_ns": [c for c in tb[0] if re.search(r"\d", c)][:8]}
    return None

sheet = list(csv.DictReader(io.open(os.path.join(OUTD, "双评_待勾表_120行.csv"), encoding="utf-8-sig")))
cols = list(sheet[0].keys())
hit = 0
new_rows = []
for r in sheet:
    mean = r[cols[3]].strip()
    ctxrow = r[cols[6]].strip()
    info = find_context(r[cols[1]].strip(), mean, ctxrow)
    if info:
        hit += 1
        ctx_txt = "  ||  ".join(" | ".join(row) for row in info["ctx"])
        ns_txt = ", ".join(x.strip() for x in info["col_ns"])
        pmc = info["pmcid"]
    else:
        ctx_txt, ns_txt, pmc = "", "", ""
    nr = dict(r)
    nr["表头"] = " | ".join(info["header"]) if info else ""
    nr["表格上下文(表头→本行)"] = ctx_txt[:600]
    nr["表内出现的n值候选"] = ns_txt
    nr["PMCID"] = pmc
    new_rows.append(nr)

print("context resolved for", hit, "/", len(sheet))

fields = ["编号", "PMID", "PMCID", "期刊", "报告均值", "均值小数位", "候选样本量n",
          "表头", "表格上下文(表头→本行)", "表内出现的n值候选", "原文片段",
          "Q1_该n是否为此均值的组样本量(是/否/不确定)", "Q2_均值乘n能否为整数(能/不能/不确定)", "备注",
          "全文链接"]
with io.open(os.path.join(OUTD, "双评_待勾表_120行.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in new_rows:
        w.writerow({k: r.get(k, "") for k in fields})
print("rewrote blinded sheet with context, cols:", len(fields))
print("sample:", {k: str(new_rows[0].get(k, ""))[:70] for k in fields[:10]})

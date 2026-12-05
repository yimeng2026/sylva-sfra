# -*- coding: utf-8 -*-
"""
Adjudicate the 4 flagged rows against the LOCAL EuropePMC XML (offline, authoritative).

R033 (PMID 35782066): rater-1 accepted n=47; rater-2 says n=47 never appears as a
      group size and suspects the mean 47.09 was mis-extracted.
R036/R053/R056 (PMID 35941979): candidate n=7; rater-2 says 7 is another count in the table.
We print the actual table cells around each mean so the evidence, not opinion, decides.
"""
import csv, io, os, re, json, html

D = r"D:\SFRA\data"
state = json.load(io.open(os.path.join(D, "fetch_state.json"), encoding="utf-8"))
XC = os.path.join(D, "xml_cache")
mp = {r["编号"]: r for r in csv.DictReader(io.open(r"D:\SFRA\kappa\内部_双评映射表_请勿发给第二人.csv", encoding="utf-8-sig"))}

def tables_of(pmcid):
    p = os.path.join(XC, pmcid + ".xml")
    if not os.path.exists(p): return []
    txt = io.open(p, encoding="utf-8", errors="ignore").read()
    out = []
    for t in re.findall(r"<table-wrap[^>]*>(.*?)</table-wrap>", txt, re.S | re.I):
        tb = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I):
            cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                     for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)]
            if cells: tb.append(cells)
        out.append(tb)
    return out

out = io.open(r"C:\Users\一梦\AppData\Local\Temp\qwenwork\adjudicate.txt", "w", encoding="utf-8")
for rid in ["R033", "R036", "R053", "R056"]:
    m = mp[rid]; pmid = m["PMID"]; mean = m["均值"]; n = m["候选n"]
    rec = state.get(pmid) or {}
    pmcid = rec.get("pmcid")
    out.write("=" * 78 + f"\n{rid}  PMID={pmid}  PMCID={pmcid}  均值={mean}  候选n={n}  期刊={m['期刊']}\n")
    if not pmcid:
        out.write("  !! no pmcid mapping locally -> cannot adjudicate offline (needs fetch)\n"); continue
    tbs = tables_of(pmcid)
    out.write(f"  tables found: {len(tbs)}\n")
    hit = 0
    for ti, tb in enumerate(tbs):
        for ri, row in enumerate(tb):
            if any(mean in c for c in row):
                hit += 1
                hdr = tb[0]
                out.write(f"  [table {ti} row {ri}] {' | '.join(row)}\n")
                out.write(f"     header: {' | '.join(hdr)}\n")
                # any cell equal to the candidate n?
                same = [c for c in row + hdr if c.strip() in (n, f"n={n}", f"N={n}", f"({n})", f"n ({n})")]
                out.write(f"     cells matching n={n}: {same if same else 'NONE in this row/header'}\n")
                if hit >= 6: break
        if hit >= 6: break
    if not hit:
        out.write("  !! the mean string was not found in any table cell of this XML\n")
    # does 47.09 (the suspected source of R033's n=47) exist anywhere?
    if rid == "R033":
        p = os.path.join(XC, pmcid + ".xml")
        raw = io.open(p, encoding="utf-8", errors="ignore").read()
        plain = html.unescape(re.sub(r"<[^>]+>", " ", raw))
        for probe in ["47.09", "47 ±", "47±", "(47)", "n = 47", "n=47", " N = 47"]:
            cnt = plain.count(probe)
            out.write(f"  probe {probe!r}: {cnt} occurrence(s)\n")
out.close()
print("written adjudicate.txt")

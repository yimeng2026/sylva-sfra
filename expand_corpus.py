# -*- coding: utf-8 -*-
"""
Expand the corpus so the pre-registered >=150 scorable-paper requirement can be met
WITHOUT lowering the bar.

For labelled papers not yet cached: resolve PMID -> PMCID via EuropePMC, then fetch
fullTextXML into xml_cache. Idempotent (skips cached), bounded batch, resumable.
"""
import csv, io, os, json, re, sys, time, urllib.request, urllib.parse
import concurrent.futures as cf

D = r"D:\SFRA\data"; PILOT = r"D:\SYLVA-ACCOUNT\pilot\data"
XC = os.path.join(D, "xml_cache"); os.makedirs(XC, exist_ok=True)
state_path = os.path.join(D, "fetch_state.json")
state = json.load(io.open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
UA = {"User-Agent": "sfra-corpus-expand"}

def get(url, timeout=25, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()
        except Exception as e:
            if i == tries - 1: return None
            time.sleep(1.5 * (i + 1))
    return None

lab = {}
for fn in ["gold_withinjournal.csv", "gold_yearmatched.csv", "gold_set_enriched.csv", "gold_matched.csv"]:
    for base in (PILOT, D):
        p = os.path.join(base, fn)
        if not os.path.exists(p): continue
        rows = list(csv.DictReader(io.open(p, encoding="utf-8-sig")))
        if not rows: continue
        c = list(rows[0].keys())
        pk = [x for x in c if "pmid" in x.lower() or x.strip().lower() == "id"]
        lk = [x for x in c if x.strip().lower() in ("label", "group", "class", "y")]
        if not pk or not lk: continue
        for r in rows:
            pm = str(r[pk[0]]).strip()
            if not pm.isdigit(): continue
            g = str(r[lk[0]]).strip().lower()
            lab[pm] = "problematic" if ("prob" in g or "撤" in g or g in ("1", "true")) else "clean"
print("labelled papers:", len(lab))

need = [p for p in lab if not (state.get(p) or {}).get("pmcid")
        or not os.path.exists(os.path.join(XC, ((state.get(p) or {}).get("pmcid") or "x") + ".xml"))]
print("papers needing fetch:", len(need))

BATCH = int(os.environ.get("BATCH", "220"))
todo = need[:BATCH]

def resolve_pmcid(pmid):
    rec = state.get(pmid) or {}
    if rec.get("pmcid") and os.path.exists(os.path.join(XC, rec["pmcid"] + ".xml")):
        return rec["pmcid"]
    if rec.get("pmcid") is None or "pmcid" not in rec:
        q = urllib.parse.quote(f'EXT_ID:{pmid} AND SRC:MED')
        b = get(f"{EPMC}/search?query={q}&format=json&resultType=core&pageSize=1")
        if not b: return None
        try:
            j = json.loads(b)
            rl = j.get("resultList", {}).get("result", [])
            if not rl: return None
            return rl[0].get("pmcid")
        except Exception: return None
    return rec["pmcid"]

def work(pmid):
    pmcid = resolve_pmcid(pmid)
    if not pmcid: return pmid, None, False
    fp = os.path.join(XC, pmcid + ".xml")
    if os.path.exists(fp): return pmid, pmcid, True
    b = get(f"{EPMC}/{pmcid}/fullTextXML", timeout=30)
    if not b: return pmid, pmcid, False
    io.open(fp, "w", encoding="utf-8").write(b.decode("utf-8", "replace"))
    return pmid, pmcid, True

done = ok = 0
with cf.ThreadPoolExecutor(max_workers=8) as ex:
    for pmid, pmcid, got in ex.map(work, todo):
        done += 1
        if pmcid:
            st = state.get(pmid) or {}
            st["pmcid"] = pmcid; st["xml"] = bool(got); state[pmid] = st
        if got: ok += 1
        if done % 40 == 0:
            json.dump(state, io.open(state_path, "w", encoding="utf-8"), ensure_ascii=False)
            print(f"  {done}/{len(todo)} attempted, {ok} xml stored")
json.dump(state, io.open(state_path, "w", encoding="utf-8"), ensure_ascii=False)
print(f"DONE attempted={done} newly_stored={ok} | cache total xml={len(os.listdir(XC))}")

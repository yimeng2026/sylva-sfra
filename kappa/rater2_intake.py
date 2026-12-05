# -*- coding: utf-8 -*-
"""Rater-2 intake: archive photos (dedup by SHA), archive transcript verbatim,
parse the markdown answer table into a machine-readable return sheet,
and derive a variable-type label with an explicit, auditable rule."""
import os, io, csv, re, json, hashlib, shutil, collections

TXT = r"C:\Users\一梦\.qwenworkcn\workspace\mx5nr3u2ba1tm3v4\uploads\pasted_1796476198707_tokr6fn.txt"
DST = r"D:\SFRA\data"
KAP = r"D:\SFRA\kappa"
SHEET = os.path.join(KAP, "双评_待勾表_120行.csv")
OUT2 = os.path.join(KAP, "双评_回收表_rater2.csv")
OUTJ = os.path.join(DST, "rater2_rows.json")

# ---------- 1) photos: dedup by sha256 ----------
cands = []
for d, pat in [(r"D:\migration\user-data\downloads", "PXL_20261205_13*.jpg")]:
    if os.path.isdir(d):
        cands += [os.path.join(d, f) for f in sorted(os.listdir(d)) if re.match(pat.replace("*", ".*"), f)]
# this round's engine copies only (previous round's are 205df0d5/50db867e/61cdf8e6)
UP = r"C:\Users\一梦\.qwenworkcn\workspace\mx5nr3u2ba1tm3v4\uploads"
THIS = ["39a371f492744abc8d7106fe981399ccf2169ec3068726f13277bac6186ceccb",
        "57faf49a827d3ea1570e7228041c3d60250314934f474469d820d7f9f656518a",
        "5adb7cceb1fb05acd629d9758f5e9cfbc5d61744d5ddaf4f1aa34777a1285dad",
        "62f1390559a06a410df6862838fa840180ea2fb6b89f1b017941f2556fb85da4"]
cands += [os.path.join(UP, f"engine-image-{h}.jpg") for h in THIS]
seen, saved = {}, []
for p in sorted(cands):
    if not os.path.isfile(p): continue
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if h in seen: continue
    seen[h] = p
    idx = len(saved) + 1
    out = os.path.join(DST, f"kappa2_photo_p{idx}.jpg")
    shutil.copy2(p, out)
    saved.append((os.path.basename(out), round(os.path.getsize(out)/1024), h[:12], os.path.basename(p)))
print("photos archived:")
for s in saved: print("   ", s)

# ---------- 2) transcript verbatim ----------
raw = io.open(TXT, encoding="utf-8").read()
io.open(os.path.join(DST, "kappa2_transcript.md"), "w", encoding="utf-8").write(raw)
print("transcript archived:", len(raw), "chars")

# ---------- 3) parse markdown table ----------
rows = {}
for line in raw.split("\n"):
    m = re.match(r"^\|\s*(R\d{3})\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|\s*(.*?)\s*\|\s*$", line.strip())
    if m:
        rid, q1, q2, note = m.groups()
        rows[rid] = {"Q1": q1, "Q2": q2, "note": note}
print("parsed rows:", len(rows))
assert len(rows) == 120, f"expected 120 rows, got {len(rows)}"

# cross-check the reviewer's own summary counts
c1 = collections.Counter(v["Q1"] for v in rows.values())
c2 = collections.Counter(v["Q2"] for v in rows.values() if v["Q2"])
print("Q1 dist:", dict(c1), "| Q2 dist:", dict(c2))
declared = {"是": 64, "否": 56}
assert c1["是"] == declared["是"] and c1["否"] == declared["否"], "Q1 counts disagree with reviewer summary"
assert c2.get("能") == 18 and c2.get("不能") == 46, "Q2 counts disagree with reviewer summary"
print("SUMMARY CROSS-CHECK: PASS (64/56 and 18/46 match the reviewer's own table)")

# ---------- 4) variable-type derivation (auditable rule) ----------
def vartype(note):
    n = note or ""
    cont = ("连续变量" in n) or ("不明" in n and "可能为连续" in n)
    if "性质不明" in n: return "unknown"
    if cont: return "continuous"
    if re.search(r"整数|评分|量表|年龄|产次|KPS|PSQI|SAS|VAS|EPDS|CES-D|Lysholm|AOFAS|Baron|依从性", n):
        return "integer"
    if "有序分类" in n: return "ordinal"
    return "unstated"

sheet = list(csv.DictReader(io.open(SHEET, encoding="utf-8-sig")))
cols = list(sheet[0].keys())
cid = cols[0]; q1c = [c for c in cols if c.startswith("Q1")][0]; q2c = [c for c in cols if c.startswith("Q2")][0]; nc = [c for c in cols if c.startswith("备注")][0]
out = []
for r in sheet:
    rid = r[cid].strip(); a = rows[rid]
    nr = dict(r); nr[q1c] = a["Q1"]; nr[q2c] = a["Q2"]; nr[nc] = a["note"]
    nr["变量类型(派生)"] = vartype(a["note"])
    out.append(nr)

fields = cols + ["变量类型(派生)"]
with io.open(OUT2, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
    for r in out: w.writerow(r)
print("wrote", OUT2)
print("vartype dist:", dict(collections.Counter(r["变量类型(派生)"] for r in out)))
print("vartype among Q1=是:", dict(collections.Counter(r["变量类型(派生)"] for r in out if r[q1c] == "是")))
print("vartype among Q1=否:", dict(collections.Counter(r["变量类型(派生)"] for r in out if r[q1c] == "否")))

json.dump(out, io.open(OUTJ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", OUTJ)

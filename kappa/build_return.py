# -*- coding: utf-8 -*-
"""Build the return sheet mechanically from the transcribed review, using ONLY the
reviewer's own Q1/Q2 mapping table. No interpretation added."""
import csv, io, os

SHEET = r"D:\双评材料\双评_待勾表_120行.csv"
OUT = r"D:\双评材料\双评_回收表.csv"

FILL1_A = "R001 R003 R006 R007 R013 R017 R021 R022 R023 R026 R028 R031 R033 R039 R040 R041 R045 R055 R057 R058 R059 R060 R061 R063 R068 R069 R074 R081 R083 R087 R092 R098 R101 R103 R105 R107 R109 R112 R113 R115 R116 R120".split()
FILL1_B = "R011 R014 R015 R016 R042 R082 R106 R110 R119".split()
FILL0_A = "R002 R008 R024 R035 R037 R043 R048 R050 R051 R052 R064 R065 R066 R067 R073 R080 R084 R091 R094 R095 R096 R100 R102".split()
FILL0_B = "R009 R010 R012 R018 R027 R029 R030 R032 R038 R044 R047 R049 R062 R070 R071 R072 R075 R076 R077 R078 R079 R090 R093 R099 R104 R108 R111 R114 R117 R118".split()
FILL0_C = "R004 R005 R019 R020 R025 R034 R036 R046 R053 R054 R056 R085 R086 R088 R089 R097".split()

REAL_N = {"R009":"3->50","R010":"3->50","R012":"25->112","R018":"11->40","R027":"18->30","R029":"3->50",
 "R030":"6->80","R032":"11->40","R038":"3->50","R044":"29->125","R047":"22->50","R049":"18->30",
 "R062":"1->30","R070":"27->60","R071":"5->45","R072":"5->45","R075":"1->30","R076":"24->50",
 "R077":"16->50","R078":"1->30","R079":"5->45","R090":"1->30","R093":"3->50","R099":"6->190",
 "R104":"16->94","R108":"29->125","R111":"25->112","R114":"28->60","R117":"10->40","R118":"32->68",
 "R011":"21->50","R014":"12->50","R015":"5->45","R016":"18->30","R042":"16->50","R082":"22->50",
 "R106":"18->30","R110":"5->45","R119":"5->45"}
BOUNDARY = {"R015":"舍入边界:距整数0.025","R016":"舍入边界:距整数0.15","R068":"舍入边界:距整数0.055",
 "R058":"舍入边界:距整数0.125","R018":"整数落在区间边界(闭区间算相容)","R032":"整数落在区间边界(闭区间算相容)",
 "R094":"整数落在区间边界(闭区间算相容)","R117":"整数落在区间边界(闭区间算相容)"}
HALFTYPE = {"R006":".5型均值,距下一整数0.25","R017":".5型均值,距下一整数0.25","R021":".5型均值,距下一整数0.25",
 "R023":".5型均值,距下一整数0.25","R039":".5型均值,距下一整数0.25","R042":".5型均值,距下一整数0.25",
 "R074":".5型均值,距下一整数0.25","R087":".5型均值,距下一整数0.25","R092":".5型均值,距下一整数0.25"}

rows = list(csv.DictReader(io.open(SHEET, encoding="utf-8-sig")))
cols = list(rows[0].keys())
cid = cols[0]; q1c = [c for c in cols if c.startswith("Q1")][0]; q2c = [c for c in cols if c.startswith("Q2")][0]; notec = [c for c in cols if c.startswith("备注")][0]

S = set
def build():
    out = []
    for r in rows:
        rid = r[cid].strip()
        notes = []
        if rid in S(FILL1_A): q1, q2 = "是", "不能"
        elif rid in S(FILL1_B): q1, q2 = "否", ""
        elif rid in S(FILL0_A): q1, q2 = "是", "能"
        elif rid in S(FILL0_B): q1, q2 = "否", ""
        elif rid in S(FILL0_C): q1, q2 = "否", ""
        else: raise SystemExit(f"[ABORT] {rid} 未出现在任何清单中 —— 拒绝静默猜测")
        if rid in (set(FILL1_B) | set(FILL0_B)) and rid in REAL_N: notes.append("实际n " + REAL_N[rid])
        if rid in S(FILL0_C): notes.append("实际n表内无法确定,需查全文")
        if rid in BOUNDARY: notes.append(BOUNDARY[rid])
        if rid in HALFTYPE: notes.append(HALFTYPE[rid])
        if rid == "R033": notes.append("n=47未见于表内上下文,按全文表头采信,优先复核")
        nr = dict(r); nr[q1c] = q1; nr[q2c] = q2; nr[notec] = "; ".join(notes)
        out.append(nr)
    return out

out = build()
with io.open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in out: w.writerow(r)
import collections
print("rows:", len(out), "| Q1:", dict(collections.Counter(r[q1c] for r in out)), "| Q2:", dict(collections.Counter(r[q2c] for r in out)))
print("coverage check: 42+9+23+30+16 =", 42+9+23+30+16, "(expect 120)")
print("wrote", OUT)

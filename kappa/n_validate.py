# -*- coding: utf-8 -*-
"""Validate the n-provenance screen against the 4 rows adjudicated from source XML,
and derive a defensible precision band (rejecting the non-discriminative 'not attested')."""
import csv, io, re, json, collections

CSVF = r"D:\SFRA\data\checked_checklist_final.csv"
rows = list(csv.DictReader(io.open(CSVF, encoding="utf-8-sig")))
cols = list(rows[0].keys())
PAIR = re.compile(r"(\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")

def flags_for(M, n, ctx):
    pairs = PAIR.findall(ctx)
    sd_ints = {int(float(sd)) for _, sd in pairs if float(sd) != n}
    mean_ints = {int(float(mm)) for mm, _ in pairs if abs(float(mm) - M) > 1e-9}
    return ("n==int(SD)" if n in sd_ints else "") + ("|n==int(mean)" if n in mean_ints else "")

print("=== screen hits on the 4 adjudicated rows (rater-2 was right on all four) ===")
for rid in ["R033", "R036", "R053", "R056"]:
    pass
# those ids are from the 120-row sheet; map by (pmid, mean, n) instead
targets = [("35782066", "50.48", 47), ("35941979", "76.5", 7), ("35941979", "81.8", 7), ("35941979", "92.8", 7)]
hits = 0
for pmid, mean, n in targets:
    for r in rows:
        if r[cols[1]].strip() == pmid and r[cols[4]].strip() == mean and int(float(r[cols[6]])) == n:
            ctx = (r[cols[9]] or "") + " || " + (r[cols[10]] or "")
            f = flags_for(float(mean), n, ctx)
            print(f"  PMID {pmid} mean {mean} n={n}: screen -> {f or 'NO HIT'}")
            if f: hits += 1
            break
print(f"screen caught {hits}/4 adjudicated defects")

tf = sum(1 for r in rows if r[cols[11]].strip() == "1")
ff = len(rows) - tf
bad_tf = bad_ff = 0
for r in rows:
    try:
        M = float(r[cols[4]]); n = int(float(r[cols[6]]))
    except Exception: continue
    ctx = (r[cols[9]] or "") + " || " + (r[cols[10]] or "")
    if flags_for(M, n, ctx):
        if r[cols[11]].strip() == "1": bad_tf += 1
        else: bad_ff += 1
tot_flag = tf + ff
prec_hi = tf / tot_flag
prec_adj = (tf - bad_tf) / tot_flag
print(f"\ntrue flags={tf}/{tot_flag} -> precision as verified = {prec_hi:.3f}")
print(f"rows with n==int(neighbour SD/mean): true-flag rows {bad_tf}, false-flag rows {bad_ff}")
print(f"if ALL of those {bad_tf} were mis-extracted: precision = {prec_adj:.3f}  (upper bound of damage)")
json.dump({"screen_caught": hits, "true_flags": tf, "total_flags": tot_flag,
           "precision_as_verified": round(prec_hi, 4),
           "true_flags_with_n_provenance_hit": bad_tf,
           "false_flags_with_n_provenance_hit": bad_ff,
           "precision_if_all_provenance_hits_are_errors": round(prec_adj, 4),
           "rejected_metric": "n not attested as group size (84.6% of true flags vs 89.0% of false flags: non-discriminative)"},
          io.open(r"D:\SFRA\data\n_screen_validated.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote n_screen_validated.json")

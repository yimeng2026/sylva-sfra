# -*- coding: utf-8 -*-
"""
Corrected provenance analysis.

Two fixes over the previous pass:
  (a) DENOMINATOR BUG: precision = P(true flag | GRIM flag). The GRIM-flag population is
      611 rows (550 true + 61 false), NOT all 877 rows. The previous script divided by 877
      and printed 0.627 -- that number is wrong and must not be used anywhere.
  (b) R053/R056 were not caught by the per-row screen, because their n=7 comes from the
      TABLE-level fallback broadcasting one row's SD integer to every mean in the table.
      So the defect is scoped by pairing mode (via=table), which is checkable.
"""
import csv, io, re, json, collections

CSVF = r"D:\SFRA\data\checked_checklist_final.csv"
rows = list(csv.DictReader(io.open(CSVF, encoding="utf-8-sig")))
cols = list(rows[0].keys())
# 0 no, 1 pmid, 2 journal, 3 group, 4 mean, 5 dec, 6 n, 7 via, 8 GRIM, 9 frag, 10 row, 11 verdict
PAIR = re.compile(r"(\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")
is_flag = lambda r: "通" not in (r[cols[8]] or "")

flag_rows = [r for r in rows if is_flag(r)]
tf = sum(1 for r in flag_rows if r[cols[11]].strip() == "1")
ff = len(flag_rows) - tf
print(f"GRIM flag rows = {len(flag_rows)} (true {tf} / false {ff})  [expect 611 = 550 + 61]")
prec_verified = tf / len(flag_rows)

def prov_flags(M, n, ctx):
    pairs = PAIR.findall(ctx)
    sd_ints = {int(float(sd)) for _, sd in pairs}
    mean_ints = {int(float(mm)) for mm, _ in pairs}
    f = []
    if n in sd_ints: f.append("n==int(SD in row)")
    if n in mean_ints and n != int(M): f.append("n==int(mean in row)")
    return f

by_via = collections.defaultdict(lambda: collections.Counter())
hit_true = hit_false = 0
for r in flag_rows:
    try:
        M = float(r[cols[4]]); n = int(float(r[cols[6]]))
    except Exception: continue
    ctx = (r[cols[9]] or "") + " || " + (r[cols[10]] or "")
    f = prov_flags(M, n, ctx)
    via = (r[cols[7]] or "?").strip()
    by_via[via]["rows"] += 1
    if f:
        by_via[via]["provenance_hit"] += 1
        if r[cols[11]].strip() == "1": hit_true += 1
        else: hit_false += 1

print("\nprovenance hits by pairing mode (within GRIM-flag rows):")
for v, c in sorted(by_via.items(), key=lambda x: -x[1]["rows"]):
    print(f"  via={v:8s} rows={c['rows']:4d} provenance_hit={c['provenance_hit']:4d} ({c['provenance_hit']/c['rows']:.1%})")
print(f"\nhits among true flags: {hit_true} | among false flags: {hit_false}")
print(f"precision as verified            = {prec_verified:.3f}")
print(f"if every true-flag hit is a mis-extraction -> {(tf-hit_true)/len(flag_rows):.3f}")

# per-paper clustering of the hits (the R036/53/56 pattern)
paper_hits = collections.Counter()
for r in flag_rows:
    try:
        M = float(r[cols[4]]); n = int(float(r[cols[6]]))
    except Exception: continue
    ctx = (r[cols[9]] or "") + " || " + (r[cols[10]] or "")
    if prov_flags(M, n, ctx) and r[cols[11]].strip() == "1":
        paper_hits[r[cols[1]].strip()] += 1
print("\ntop papers with provenance-hit true flags:", paper_hits.most_common(6))

res = {
 "correction_note": "previous script divided by all 877 rows and printed 0.627; correct denominator is the 611 GRIM-flag rows",
 "flag_population": {"total": len(flag_rows), "true": tf, "false": ff},
 "precision_as_verified": round(prec_verified, 4),
 "provenance_hits": {"in_true_flags": hit_true, "in_false_flags": hit_false},
 "precision_if_all_true_flag_hits_are_errors": round((tf - hit_true) / len(flag_rows), 4),
 "by_pairing_mode": {k: dict(v) for k, v in by_via.items()},
 "top_papers_with_hits": paper_hits.most_common(8),
}
json.dump(res, io.open(r"D:\SFRA\data\n_screen_corrected.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nwrote n_screen_corrected.json")

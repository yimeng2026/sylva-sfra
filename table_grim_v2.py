# -*- coding: utf-8 -*-
"""
SFRA extraction fix — v2 table-aware (mean, n) pairing.

Defects in v1 (table_grim.py) that produced the mis-paired n values found by human review:
  D1  broadcast   : any single distinct 'n=' anywhere in the whole table became tbl_n and was
                    assigned to EVERY mean in that table (line 41-44, 61).
  D2  bare integer: the first integer cell in a row (5..5000) was taken as n with no semantic
                    check (line 56-60) -> event counts, deaths, time points became "n".
  D3  regex leak  : r"n\\s*=?\\s*(\\d+)" matches the trailing 'n' of words like "men 26",
                    so 26 was read as a group size.

Fix rules (each is testable):
  R1  n may only come from a HEADER/label cell, and only in an explicit sample-size form
      with a left boundary that is not a letter: (n=42) / n = 42 / N=42 / (N 42).
  R2  column-resolved: the n must belong to the header of the COLUMN the mean sits in
      (position-aware). A table-level n is used only when the table has exactly one
      numeric data column AND that column header carries the n.
  R3  no bare-integer fallback.
  R4  if no attested n can be resolved for a mean, emit NOTHING (None) instead of guessing.
      Losing scorable rows is the intended, honest cost.

Every emitted pair carries provenance so downstream review can audit it.
"""
import re, html, json, os, sys

_N_EXPLICIT = re.compile(r"(?<![A-Za-z])(?:[nN])\s*(?:=|is)?\s*\(?\s*(\d{1,4})\s*\)?(?![0-9])")
_MEANSD = re.compile(r"(\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")


def _cells(tr):
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
            for c in re.findall(r"<t[hd]\b.*?</t[hd]>", tr, re.S | re.I)]


def _n_from_label(text):
    """Explicit sample-size tokens only, with a non-letter left boundary."""
    out = []
    for m in re.finditer(r"(?<![A-Za-z])([nN])\s*(?:=|is)?\s*\(?\s*(\d{1,4})\s*\)?(?![0-9])", text):
        # require it to look like an annotation: '=' present, or bracketed, or 'N ' + digits
        seg = text[max(0, m.start() - 1):m.end() + 1]
        if "=" in m.group(0) or "(" in seg or m.group(1) == "N":
            out.append(int(m.group(2)))
    return out


def _n_from_rowlabel(text):
    """Group size written in the ROW label, e.g. 'Comparison group (50)' or
    'Control group ( n = 68)'. Trailing parenthesised integer only, so that
    'Age (years)' or 'BMI (kg/m2)' cannot be mistaken for a sample size."""
    m = re.search(r"\(\s*(?:[nN]\s*=\s*)?(\d{1,4})\s*\)\s*$", (text or "").strip())
    if m:
        v = int(m.group(1))
        if 5 <= v <= 5000:
            return v
    return None


def _caption_n(tb_wrap_html):
    """R7: group size written in the table caption/label rather than a header cell.
    Accepted ONLY if the caption yields exactly one distinct explicit n value; two or more
    different values mean the arms differ and column resolution is required -> refuse."""
    seg = ""
    for tag in ("caption", "label"):
        for m in re.findall(rf"<{tag}\b.*?</{tag}>", tb_wrap_html, re.S | re.I):
            seg += " " + re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m)))
    vals = set(_n_from_label(seg))
    return vals.pop() if len(vals) == 1 else None


def parse_tables_v2(xml):
    """Return list of dicts: mean, dec, sd, n, method, col_header, row_label.

    Iterates table-wraps when present (so captions are visible), else bare <table> blocks.
    """
    res = []
    wraps = re.findall(r"<table-wrap\b.*?</table-wrap>", xml, re.S | re.I)
    units = []
    for w in wraps:
        cap_n = _caption_n(w)
        for t in re.findall(r"<table\b.*?</table>", w, re.S | re.I):
            units.append((t, cap_n))
    if not units:
        units = [(t, None) for t in re.findall(r"<table\b.*?</table>", xml, re.S | re.I)]
    for tb_html, cap_n in units:
        rows = re.findall(r"<tr\b.*?</tr>", tb_html, re.S | re.I)
        grid = [_cells(tr) for tr in rows]
        grid = [g for g in grid if g]
        if not grid:
            continue
        # header rows = leading rows that contain no mean±SD
        h = 0
        while h < len(grid) and not any(_MEANSD.search(c) for c in grid[h]):
            h += 1
        headers = grid[:max(h, 1)]
        body = grid[max(h, 1):]
        # per-column n, resolved from header cells at that column index
        coln = {}
        for ci in range(max(len(r) for r in headers) if headers else 0):
            for hr in headers:
                if ci < len(hr):
                    cand = _n_from_label(hr[ci])
                    if cand:
                        coln[ci] = cand[0]
                        break
        # single-column case: one numeric column overall -> its header n applies to all rows
        single_n = None
        numeric_cols = {ci for ci in range(max((len(r) for r in body), default=0))
                        if any(_MEANSD.search(r[ci]) for r in body if ci < len(r))}
        if len(numeric_cols) == 1:
            ci = next(iter(numeric_cols))
            hdr_text = " ".join(hr[ci] for hr in headers if ci < len(hr))
            cand = _n_from_label(hdr_text)
            if cand:
                single_n = cand[0]
        for row in body:
            row_label = row[0] if row else ""
            rln = _n_from_rowlabel(row_label)
            for ci, c in enumerate(row):
                m = _MEANSD.search(c)
                if not m:
                    continue
                ms = m.group(1)
                d = len(ms.split(".")[1]) if "." in ms else 0
                if not (1 <= d <= 4):
                    continue
                n, method = None, None
                if ci in coln:                      # column header is the most specific source
                    n, method = coln[ci], "column_header"
                elif rln is not None:               # row label carries this group's size
                    n, method = rln, "row_label"
                elif single_n is not None:
                    n, method = single_n, "single_column_header"
                elif cap_n is not None:             # R7 caption-level unique n
                    n, method = cap_n, "caption_unique"
                if n is None:
                    res.append(dict(mean=float(ms), dec=d, sd=float(m.group(2)), n=None,
                                    method="no_attested_n", col_header="", row_label=row_label))
                else:
                    hdr = ""
                    for hr in headers:
                        if ci < len(hr):
                            hdr = hr[ci]; break
                    res.append(dict(mean=float(ms), dec=d, sd=float(m.group(2)), n=n,
                                    method=method, col_header=hdr, row_label=row_label))
    return res


# ------------------------------------------------------------------ synthetic self-test
CASES = [
    # (name, xml, expect)
    ("header n per column", """
<table><tr><th>Characteristic</th><th>Treatment (n=42)</th><th>Placebo (n=40)</th></tr>
<tr><td>Age</td><td>55.10 ± 5.20</td><td>54.99 ± 5.10</td></tr></table>""",
     lambda r: all(x["n"] in (42, 40) for x in r if x["mean"] == 55.10) and
               any(x["n"] == 40 for x in r if x["mean"] == 54.99)),

    ("no n anywhere -> must refuse", """
<table><tr><th>Group</th><th>Mean ± SD</th></tr>
<tr><td>A</td><td>76.5 ± 7.7</td></tr></table>""",
     lambda r: all(x["n"] is None for x in r)),

    ("bare integer cell is NOT n (event count)", """
<table><tr><th>Outcome</th><th>Events</th><th>Mean ± SD</th></tr>
<tr><td>Death</td><td>12</td><td>46.25 ± 6.1</td></tr></table>""",
     lambda r: all(x["n"] is None for x in r if x["mean"] == 46.25)),

    ("'men 26' must not be read as n", """
<table><tr><th>Group</th><th>men 26</th><th>Score</th></tr>
<tr><td>X</td><td>1.0</td><td>38.53 ± 4.2</td></tr></table>""",
     lambda r: all(x["n"] is None for x in r if x["mean"] == 38.53)),

    ("single numeric column with header n applies to all rows", """
<table><tr><th>Time</th><th>Blood loss (n=50)</th></tr>
<tr><td>0h</td><td>118.19 ± 20.1</td></tr>
<tr><td>24h</td><td>92.80 ± 15.3</td></tr></table>""",
     lambda r: all(x["n"] == 50 for x in r if x["n"] is not None) and
               sum(1 for x in r if x["n"] == 50) == 2),

    ("time-point integer not used as n", """
<table><tr><th>Indicator</th><th>T1</th><th>T8</th></tr>
<tr><td>Score</td><td>140.6 ± 12</td><td>147.3 ± 11</td></tr></table>""",
     lambda r: all(x["n"] is None for x in r)),

    ("row label (50) is the group size", """
<table><tr><th>Group</th><th>Gender (male/female)</th><th>Education level</th><th>Age (years)</th></tr>
<tr><td>College and above</td><td>High school and below</td></tr>
<tr><td>Comparison group (50)</td><td>32/18</td><td>24</td><td>26.31 ± 3.51</td></tr>
<tr><td>Observation group (50)</td><td>31/19</td><td>22</td><td>26.30 ± 3.52</td></tr></table>""",
     lambda r: all(x["n"] == 50 and x["method"] == "row_label" for x in r)),

    ("row label ( n = 68) is the group size", """
<table><tr><th>Groups</th><th>Male ( n )</th><th>Age (years)</th></tr>
<tr><td>Control group ( n = 68)</td><td>31</td><td>46.72 ± 12.4</td></tr></table>""",
     lambda r: len(r) == 1 and r[0]["n"] == 68),

    ("column header n wins over row label when both exist", """
<table><tr><th>Group</th><th>Score (n=40)</th></tr>
<tr><td>Treatment (50)</td><td>12.5 ± 2.1</td></tr></table>""",
     lambda r: len(r) == 1 and r[0]["n"] == 40 and r[0]["method"] == "column_header"),

    ("'Age (years)' must never become n", """
<table><tr><th>Group</th><th>Age (years)</th><th>BMI (kg/m2)</th></tr>
<tr><td>Arm 1</td><td>45.2 ± 6.1</td><td>23.1 ± 3.0</td></tr></table>""",
     lambda r: all(x["n"] is None for x in r)),

    ("caption with a unique n is usable", """
<table-wrap><label>Table 3</label><caption>Wound changes, Vacuum sealing drainage group (n = 65) vs Routine group (n = 65)</caption>
<table><tr><th>Item</th><th>Value</th></tr>
<tr><td>Granulation</td><td>12.5 ± 2.1</td></tr></table></table-wrap>""",
     lambda r: len(r) == 1 and r[0]["n"] == 65 and r[0]["method"] == "caption_unique"),

    ("caption with TWO different n values must refuse (ambiguous)", """
<table-wrap><caption>Comparison: A (n = 40) versus B (n = 55)</caption>
<table><tr><th>Item</th><th>Score</th></tr>
<tr><td>x</td><td>12.5 ± 2.1</td></tr></table></table-wrap>""",
     lambda r: len(r) == 1 and r[0]["n"] is None),
]


def selftest():
    ok = True
    for name, xml, check in CASES:
        r = parse_tables_v2(xml)
        good = bool(r) and check(r)
        ok = ok and good
        print(f"  [{'PASS' if good else 'FAIL'}] {name}   pairs={len(r)} "
              f"ns={sorted({x['n'] for x in r}, key=lambda v:(v is None, v))}")
    print("[EXTRACTOR v2 SELFTEST]", "PASS" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(0 if selftest() else 1)
    print("usage: python table_grim_v2.py --selftest")

"""
SFRA F1 (v3) — TABLE-AWARE (mean,n) pairing (this is the "勾" step).
Parse EuropePMC fullTextXML <table> blocks row/column aligned; pair a mean±SD
cell with an integer n in the SAME row, or a single table-level n. Far more
reliable than the text-window heuristic. Emits per-pair provenance for review.
"""
import json, os, csv, re, sys, urllib.request, socket, statistics, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grim import grim_pass
socket.setdefaulttimeout(20)
UA={'User-Agent':'sfra-table'}
EPMC="https://www.ebi.ac.uk/europepmc/webservices/rest"
D=r'D:\SYLVA-ACCOUNT\pilot\data'; OUT=r'D:\SFRA\data'
XMLC=os.path.join(OUT,'xml_cache'); os.makedirs(XMLC,exist_ok=True)

def _get(url, timeout=20):
    req=urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()

def fetch_xml(pmcid):
    fp=os.path.join(XMLC,pmcid.replace('/','_'))+'.xml'
    if os.path.exists(fp): return open(fp,encoding='utf-8',errors='replace').read()
    try:
        xml=_get(f"{EPMC}/{pmcid}/fullTextXML").decode('utf-8','replace')
        open(fp,'w',encoding='utf-8').write(xml); return xml
    except Exception: return None

_MEANSD=re.compile(r"(\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)")
_INT=re.compile(r"^\s*(\d{1,4})\s*$")
_NLBL=re.compile(r"n\s*=?\s*(\d+)", re.I)

def cell_text(td):
    return re.sub(r'<[^>]+>',' ', td).strip()

def parse_tables(xml):
    """return list of (mean, d, n, method)"""
    out=[]
    for tb in re.findall(r'<table\b.*?</table>', xml, re.S|re.I):
        rows=re.findall(r'<tr\b.*?</tr>', tb, re.S|re.I)
        # table-level single n (e.g., a header cell 'n = 45' or 'N=45')
        tbl_n=None
        nfound=_NLBL.findall(re.sub(r'<[^>]+>',' ',tb))
        nuniq=set(int(x) for x in nfound)
        if len(nuniq)==1: tbl_n=nuniq.pop()
        for tr in rows:
            cells=[cell_text(c) for c in re.findall(r'<t[dh]\b.*?</t[dh]>', tr, re.S|re.I)]
            means=[]
            for c in cells:
                mm=_MEANSD.search(c)
                if mm:
                    ms=mm.group(1); d=len(ms.split('.')[1]) if '.' in ms else 0
                    if 1<=d<=4: means.append((float(ms),d))
            if not means: continue
            # row-level n: an integer cell not equal to a mean/sd
            row_n=None
            for c in cells:
                im=_INT.match(c)
                if im:
                    v=int(im.group(1))
                    if 5<=v<=5000: row_n=v; break
            n = row_n if row_n else tbl_n
            if n is None: continue
            for (ms,d) in means:
                out.append((ms,d,n,'row' if row_n else 'table'))
    return out

def analyze(pmid, pmcid):
    xml=fetch_xml(pmcid)
    if not xml: return pmid,[]
    return pmid, parse_tables(xml)

# use cached pmcids from prior runs (both groups), limited
cache=json.load(open(os.path.join(OUT,'grim_cache2.json'),encoding='utf-8'))
gold=list(csv.DictReader(open(os.path.join(D,'gold_withinjournal.csv'),encoding='utf-8')))
lab={str(r['pmid']):('problematic' if str(r['label']).lower()=='problematic' else 'clean') for r in gold}
have=[(p,a['pmcid']) for p,a in cache.items() if a.get('pmcid') and p in lab]
prob=[x for x in have if lab[x[0]]=='problematic'][:30]
clean=[x for x in have if lab[x[0]]!='problematic'][:30]
sample=prob+clean
print(f"parsing {len(sample)} tables-bearing papers (prob {len(prob)} clean {len(clean)})")

res={}
with cf.ThreadPoolExecutor(max_workers=6) as ex:
    for pmid,pairs in ex.map(lambda t: analyze(t[0],t[1]), sample):
        res[pmid]=pairs

# per-paper fail_rate on table-paired (mean,n); require >=2 pairs
detail=[]; per={}
for pmid,pairs in res.items():
    if len(pairs)<2: continue
    fails=0
    for (ms,d,n,meth) in pairs:
        ok=grim_pass(ms,n,decimals=d)
        fails += (ok is False)
        detail.append({'pmid':pmid,'label':lab[pmid],'mean':ms,'dec':d,'n':n,'via':meth,'grim_ok':ok})
    per[pmid]={'label':lab[pmid],'n_pairs':len(pairs),'fail_rate':round(fails/len(pairs),4)}
csv.DictWriter(open(os.path.join(OUT,'pairing_detail.csv'),'w',newline='',encoding='utf-8'),
               fieldnames=['pmid','label','mean','dec','n','via','grim_ok']).write_row.__self__.writerow.__self__ if False else None
with open(os.path.join(OUT,'pairing_detail.csv'),'w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=['pmid','label','mean','dec','n','via','grim_ok']); w.writeheader(); [w.writerow(r) for r in detail]
json.dump(per,open(os.path.join(OUT,'grim_table_group.json'),'w',encoding='utf-8'),indent=1)
ps=[v for v in per.values() if v['label']=='problematic']; cs=[v for v in per.values() if v['label']!='problematic']
print(f"scored prob={len(ps)} clean={len(cs)} pairs_total={len(detail)}")
if ps: print("prob mean fail_rate=%.3f"%statistics.mean([x['fail_rate'] for x in ps]))
if cs: print("clean mean fail_rate=%.3f"%statistics.mean([x['fail_rate'] for x in cs]))
print("WROTE pairing_detail.csv + grim_table_group.json")

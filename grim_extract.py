"""
SFRA F1 (v2) — improved (mean, n) extraction from EuropePMC full text + GRIM.
Wider n-pairing window, table-cell numbers, DOI fallback for PMCID, MIN_PAIRS=2.
"""
import json, os, csv, re, sys, urllib.request, urllib.parse, socket, statistics, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grim import grim_pass
socket.setdefaulttimeout(22)
UA={'User-Agent':'sfra-grim'}
EPMC="https://www.ebi.ac.uk/europepmc/webservices/rest"
D=r'D:\SYLVA-ACCOUNT\pilot\data'; OUT=r'D:\SFRA\data'; os.makedirs(OUT,exist_ok=True)
MIN_PAIRS=2

def _get(url, timeout=22):
    req=urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()

def find_pmcid(pmid, doi=None):
    for q in [f"EXT_ID:{pmid}"] + ([f'DOI:"{doi}"'] if doi else []):
        try:
            j=json.loads(_get(f"{EPMC}/search?query={urllib.parse.quote(q)}&resultType=core&format=json"))
            rs=j.get('resultList',{}).get('result',[])
            if rs and rs[0].get('pmcid'): return rs[0]['pmcid']
        except Exception: pass
    return None

def fetch_xml(pmcid):
    try: return _get(f"{EPMC}/{pmcid}/fullTextXML").decode('utf-8','replace')
    except Exception: return None

_MEANSD=re.compile(r"(\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-|~)\s*(\d+(?:\.\d+)?)")
_N=re.compile(r"n\s*=\s*(\d+)", re.I)
def strip_tags(xml):
    txt=re.sub(r'<[^>]+>', ' ', xml); return re.sub(r'\s+',' ', txt)

def extract_mean_n(xml):
    t=strip_tags(xml); pairs=[]
    for m in _MEANSD.finditer(t):
        mean_s=m.group(1)
        d=len(mean_s.split('.')[1]) if '.' in mean_s else 0
        if d==0 or d>4: continue
        lo=max(0,m.start()-320); hi=min(len(t), m.end()+320)
        nm=_N.search(t[lo:hi])
        if nm:
            n=int(nm.group(1))
            if 2<=n<=5000: pairs.append((float(mean_s), d, n))
    return list(dict.fromkeys(pairs))

def analyze(pmid, doi):
    pmcid=find_pmcid(pmid, doi)
    if not pmcid: return {'pmid':pmid,'pmcid':None,'n_pairs':0,'fail_rate':None}
    xml=fetch_xml(pmcid)
    if not xml: return {'pmid':pmid,'pmcid':pmcid,'n_pairs':0,'fail_rate':None}
    pairs=extract_mean_n(xml)
    if len(pairs)<MIN_PAIRS: return {'pmid':pmid,'pmcid':pmcid,'n_pairs':len(pairs),'fail_rate':None}
    fails=sum(1 for (mean,d,n) in pairs if grim_pass(mean,n,decimals=d) is False)
    return {'pmid':pmid,'pmcid':pmcid,'n_pairs':len(pairs),'fail_rate':round(fails/len(pairs),4),'fails':fails}

gold=list(csv.DictReader(open(os.path.join(D,'gold_withinjournal.csv'),encoding='utf-8')))
prob=[r for r in gold if str(r['label']).lower()=='problematic']
clean=[r for r in gold if str(r['label']).lower()!='problematic']
N=int(sys.argv[1]) if len(sys.argv)>1 else 90
sample=[('clean',r) for r in clean[:N]]+[('problematic',r) for r in prob[:N]]
print(f"sample {len(sample)} (clean-first {min(N,len(clean))} + prob {min(N,len(prob))})")

cache_path=os.path.join(OUT,'grim_cache2.json')
cache=json.load(open(cache_path,encoding='utf-8')) if os.path.exists(cache_path) else {}
def work(item):
    lab,r=item; pmid=str(r['pmid'])
    if pmid in cache: return lab, cache[pmid]
    a=analyze(pmid, r.get('doi')); cache[pmid]=a
    return lab,a

rows=[]
with cf.ThreadPoolExecutor(max_workers=8) as ex:
    for lab,a in ex.map(work, sample):
        rows.append((lab,a)); json.dump(cache,open(cache_path,'w',encoding='utf-8'))

def summarize(lab):
    sub=[a for l,a in rows if l==lab]
    scored=[a for a in sub if a.get('fail_rate') is not None]
    got=sum(1 for a in sub if a.get('pmcid')); tot=sum(a.get('n_pairs',0) for a in sub)
    print(f"{lab:12s} n={len(sub)} pmcid={got} scored(>= {MIN_PAIRS})={len(scored)} pairs={tot} "
          f"mean_fail_rate={round(statistics.mean([a['fail_rate'] for a in scored]),3) if scored else 'NA'}")
    return scored
ps=summarize('problematic'); cs=summarize('clean')
json.dump({'problematic':ps,'clean':cs},open(os.path.join(OUT,'grim_group.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print("WROTE grim_group.json  (scored prob=%d clean=%d)"%(len(ps),len(cs)))

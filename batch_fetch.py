"""Batch-fetch EuropePMC full texts into xml_cache for SFRA F1 scaling.
Self-contained; resumable via fetch_state.json. Usage: python batch_fetch.py [N]"""
import json, os, csv, re, sys, urllib.request, urllib.parse, socket, time, concurrent.futures as cf
socket.setdefaulttimeout(18)
UA={'User-Agent':'sfra-batch'}
EPMC="https://www.ebi.ac.uk/europepmc/webservices/rest"
D=r'D:\SYLVA-ACCOUNT\pilot\data'
XMLC=r'D:\SFRA\data\xml_cache'; os.makedirs(XMLC,exist_ok=True)
STATE=os.path.join(r'D:\SFRA\data','fetch_state.json')

def _get(url, timeout=18):
    req=urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()

def find_pmcid(pmid, doi=None):
    for q in [f"EXT_ID:{pmid}"] + ([f'DOI:"{doi}"'] if doi else []):
        for attempt in range(2):
            try:
                j=json.loads(_get(f"{EPMC}/search?query={urllib.parse.quote(q)}&resultType=core&format=json"))
                rs=j.get('resultList',{}).get('result',[])
                if rs and rs[0].get('pmcid'): return rs[0]['pmcid']
                break
            except Exception:
                if attempt==0: time.sleep(1.5)
    return None

def fetch_xml(pmcid):
    fp=os.path.join(XMLC,pmcid.replace('/','_')+'.xml')
    if os.path.exists(fp) and os.path.getsize(fp)>1000: return True
    try:
        xml=_get(f"{EPMC}/{pmcid}/fullTextXML").decode('utf-8','replace')
        open(fp,'w',encoding='utf-8').write(xml); return True
    except Exception: return False

state=json.load(open(STATE,encoding='utf-8')) if os.path.exists(STATE) else {}
gold=list(csv.DictReader(open(os.path.join(D,'gold_withinjournal.csv'),encoding='utf-8')))
# seed state: pmids already having pmcid in grim_cache2 -> need xml fetch
gc=json.load(open(os.path.join(r'D:\SFRA\data','grim_cache2.json'),encoding='utf-8'))
for pmid,a in gc.items():
    if a.get('pmcid') and pmid not in state:
        state[pmid]={'pmcid':a['pmcid'],'xml':os.path.exists(os.path.join(XMLC,a['pmcid'].replace('/','_')+'.xml'))}
N=int(sys.argv[1]) if len(sys.argv)>1 else 100
todo=[]
for grp,rows in (('problematic',[r for r in gold if str(r['label']).lower()=='problematic']),
                 ('clean',[r for r in gold if str(r['label']).lower()!='problematic'])):
    for r in rows:
        pmid=str(r['pmid'])
        st=state.get(pmid)
        if st is None or (st.get('pmcid') and not st.get('xml')):
            todo.append((pmid, r.get('doi'), st.get('pmcid') if st else None))
        if len(todo)>=N*2: break
    if len(todo)>=N*2: break
todo=todo[:N*2]
print(f"todo this batch: {len(todo)} (state size {len(state)})")

def work(t):
    pmid,doi,known=t
    pmcid=known or find_pmcid(pmid,doi)
    if not pmcid: return pmid,None,False
    ok=fetch_xml(pmcid)
    return pmid,pmcid,ok

done=0; gotxml=0
with cf.ThreadPoolExecutor(max_workers=8) as ex:
    for pmid,pmcid,ok in ex.map(work,todo):
        if pmcid: state[pmid]={'pmcid':pmcid,'xml':ok}
        if ok: gotxml+=1
        done+=1
        if done%40==0:
            json.dump(state,open(STATE,'w',encoding='utf-8'),ensure_ascii=False)
json.dump(state,open(STATE,'w',encoding='utf-8'),ensure_ascii=False)
tot_xml=len([f for f in os.listdir(XMLC) if f.endswith('.xml')])
print(f"batch done={done} new_xml={gotxml}  xml_cache_total={tot_xml}  state={len(state)}")

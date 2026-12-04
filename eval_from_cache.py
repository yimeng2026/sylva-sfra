import json, os, csv, statistics
OUT=r'D:\SFRA\data'; D=r'D:\SYLVA-ACCOUNT\pilot\data'
cache=json.load(open(os.path.join(OUT,'grim_cache2.json'),encoding='utf-8'))
gold=list(csv.DictReader(open(os.path.join(D,'gold_withinjournal.csv'),encoding='utf-8')))
lab={str(r['pmid']):('problematic' if str(r['label']).lower()=='problematic' else 'clean') for r in gold}
groups={'problematic':[], 'clean':[]}
got={'problematic':0,'clean':0}; scored={'problematic':0,'clean':0}
for pmid,a in cache.items():
    g=lab.get(pmid)
    if not g: continue
    got[g]+= (1 if a.get('pmcid') else 0)
    if a.get('fail_rate') is not None:
        groups[g].append(a); scored[g]+=1
for g in groups:
    tot=len([p for p in cache if lab.get(p)==g])
    fr=[a['fail_rate'] for a in groups[g]]
    print(f"{g:12s} cached={tot} pmcid={got[g]} scored(>=2 pairs)={scored[g]} mean_fail_rate={round(statistics.mean(fr),3) if fr else 'NA'}")
json.dump({'problematic':groups['problematic'],'clean':groups['clean']},
          open(os.path.join(OUT,'grim_group.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print("WROTE grim_group.json")

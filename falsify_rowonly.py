import json, os, csv, numpy as np, statistics
np.random.seed(7)
OUT=r'D:\SFRA\data'; D=r'D:\SYLVA-ACCOUNT\pilot\data'
gold=list(csv.DictReader(open(os.path.join(D,'gold_withinjournal.csv'),encoding='utf-8')))
lab={str(r['pmid']):('problematic' if str(r['label']).lower()=='problematic' else 'clean') for r in gold}
# ONLY trust row-aligned pairs (mean & n in same table row)
from collections import defaultdict
per=defaultdict(list)
for r in csv.DictReader(open(os.path.join(OUT,'pairing_detail.csv'),encoding='utf-8')):
    if r['via']!='row': continue
    per[r['pmid']].append(r['grim_ok']=='True')
rows={p:(lab.get(p), (sum(1 for x in v if not x)/len(v)) if len(v)>=2 else None, len(v)) for p,v in per.items()}
pr=[fr for (l,fr,n) in rows.values() if l=='problematic' and fr is not None]
cl=[fr for (l,fr,n) in rows.values() if l=='clean' and fr is not None]
print(f"row-only: scored prob={len(pr)} clean={len(cl)} (of {len(per)} papers with row pairs)")
if pr: print("prob mean fail=%.3f"%statistics.mean(pr))
if cl: print("clean mean fail=%.3f"%statistics.mean(cl))
def auc(y,s):
    pos=s[y==1];neg=s[y==0]
    if len(pos)==0 or len(neg)==0: return float('nan')
    return sum((p>n)+0.5*(p==n) for p in pos for n in neg)/(len(pos)*len(neg))
if len(pr)>=3 and len(cl)>=3:
    y=np.array([1]*len(pr)+[0]*len(cl)); s=np.array(pr+cl); obs=auc(y,s)
    perm=[]
    for _ in range(10000):
        idx=np.random.permutation(len(y)); perm.append(auc(y[idx],s))
    perm=np.array(perm); p=2*min((perm>=obs).mean(),(perm<=obs).mean())
    kill=(p<0.05) and (obs-0.5>0.1)
    print(f"ROW-ONLY AUC={obs:.3f} perm p={p:.4f} KILL={'PASS' if kill else 'FAIL'}")
    json.dump({'scored_prob':len(pr),'scored_clean':len(cl),'mean_prob':round(float(statistics.mean(pr)),3),
        'mean_clean':round(float(statistics.mean(cl)),3),'auc':round(float(obs),3),'perm_p':round(float(p),4),
        'kill':'PASS' if kill else 'FAIL'},open(os.path.join(OUT,'falsify_rowonly.json'),'w'),indent=1)
else:
    print("=> row-only 可评分样本不足(<3/组)：表格行对齐的 (mean,n) 在高 OA 撤稿刊里极稀疏，F1 无法在自动/半自动配对下成立。")
    json.dump({'scored_prob':len(pr),'scored_clean':len(cl),'note':'insufficient row-only pairs'},
              open(os.path.join(OUT,'falsify_rowonly.json'),'w'),indent=1)

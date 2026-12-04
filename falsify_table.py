import json, os, numpy as np
np.random.seed(7)
OUT=r'D:\SFRA\data'
per=json.load(open(os.path.join(OUT,'grim_table_group.json'),encoding='utf-8'))
pr=[v['fail_rate'] for v in per.values() if v['label']=='problematic']
cl=[v['fail_rate'] for v in per.values() if v['label']!='problematic']
y=np.array([1]*len(pr)+[0]*len(cl)); s=np.array(pr+cl)
def auc(y,s):
    pos=s[y==1];neg=s[y==0]
    if len(pos)==0 or len(neg)==0: return float('nan')
    return sum((p>n)+0.5*(p==n) for p in pos for n in neg)/(len(pos)*len(neg))
obs=auc(y,s)
perm=[]
for _ in range(10000):
    idx=np.random.permutation(len(y)); perm.append(auc(y[idx],s))
perm=np.array(perm)
p=2*min((perm>=obs).mean(),(perm<=obs).mean())
print(f"n_prob={len(pr)} n_clean={len(cl)} mean fail prob={np.mean(pr):.3f} clean={np.mean(cl):.3f}")
print(f"table-aware GRIM fail-rate AUC={obs:.3f}  permutation p={p:.4f}")
kill=(p<0.05) and (obs-0.5>0.1)
print("KILL:", "PASS (判别力信号)" if kill else "FAIL (无/样本不足)")
json.dump({'n_prob':len(pr),'n_clean':len(cl),'mean_prob':round(float(np.mean(pr)),3),
 'mean_clean':round(float(np.mean(cl)),3),'auc':round(float(obs),3),'perm_p':round(float(p),4),
 'kill':'PASS' if kill else 'FAIL'},open(os.path.join(OUT,'falsify_table.json'),'w'),indent=1)

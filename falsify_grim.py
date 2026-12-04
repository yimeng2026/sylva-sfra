import json, os, numpy as np, random
np.random.seed(3); random.seed(3)
OUT=r'D:\SFRA\data'
g=json.load(open(os.path.join(OUT,'grim_group.json'),encoding='utf-8'))
pr=[a['fail_rate'] for a in g['problematic'] if a.get('fail_rate') is not None]
cl=[a['fail_rate'] for a in g['clean'] if a.get('fail_rate') is not None]
y=np.array([1]*len(pr)+[0]*len(cl)); s=np.array(pr+cl)
def auc(y,s):
    pos=s[y==1];neg=s[y==0]
    if len(pos)==0 or len(neg)==0: return float('nan')
    u=sum((p>n)+0.5*(p==n) for p in pos for n in neg); return u/(len(pos)*len(neg))
obs=auc(y,s)
# permutation test (label shuffle)
perm=[]
for _ in range(5000):
    yy=y.copy(); idx=np.random.permutation(len(yy)); yy=yy[idx]
    perm.append(auc(yy,s))
perm=np.array(perm)
p=max(((perm>=obs).mean()),((perm<=obs).mean()))  # two-sided-ish
print(f"n_prob={len(pr)} n_clean={len(cl)}  mean fail_rate prob={np.mean(pr):.3f} clean={np.mean(cl):.3f}")
print(f"observed AUC(GRIM fail_rate) = {obs:.3f}")
print(f"permutation null mean={perm.mean():.3f} sd={perm.std():.3f}  two-sided p={p:.3f}")
kill = (p<0.05) and (abs(obs-0.5)>0.1)
print("KILL (has discriminative power):", "PASS" if kill else "FAIL — 无判别力/样本不足")
json.dump({'n_prob':len(pr),'n_clean':len(cl),'mean_prob':round(float(np.mean(pr)),3),
           'mean_clean':round(float(np.mean(cl)),3),'auc':round(float(obs),3),'perm_p':round(float(p),3),
           'kill':'PASS' if kill else 'FAIL'},open(os.path.join(OUT,'falsify_grim.json'),'w'),indent=1)

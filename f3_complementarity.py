# F3: GRIM(人工核对) x LLM-RIA 互补性检验 —— 纯本地，可证伪
# 预注册判据（先写死，不许事后挑）：
#   RQ-F3a 互补性: 期刊内分层 AUC(combo) - max(AUC(RIA), AUC(GRIM)) 的配对 bootstrap CI 下界 > 0 -> PASS, 否则 FAIL
#   RQ-F3b 置换: 期刊内置换 GRIM 分数, 重算 combo, 得 p(combo > RIA alone); p<0.05 且 F3a PASS 才算互补成立
#   RQ-F3c 残差覆盖: RIA 期刊内后 50% 中的撤稿论文, GRIM 真红旗能额外覆盖多少(相对 RIA-only top-half 召回)
#   相关性: Spearman(RIA, GRIM) 接近 0 是互补前提, 报告之
import csv, json, os, sys
import numpy as np

SFRA = r"D:\SFRA\data"
PIL  = r"D:\SYLVA-ACCOUNT\pilot\data"
OUT  = r"D:\SFRA\data\f3_result.json"
LOG  = r"D:\SFRA\data\f3_report.txt"

rng = np.random.default_rng(7)
lines = []
def log(s):
    lines.append(s); 
    try: print(s)
    except Exception: print(s.encode('ascii','replace').decode())

# ---------- 1) 人工核对表 -> 论文级 GRIM 信号 ----------
rows = list(csv.reader(open(os.path.join(SFRA,"checked_checklist_final.csv"), encoding="utf-8-sig")))
hdr, body = rows[0], rows[1:]
log("header: " + " | ".join(hdr))
IDX = {}
for i,h in enumerate(hdr):
    IDX[h]=i
# 按位置取: 1=PMID, 2=期刊, 3=组别, 8=GRIM自动, 11=人工核对
def col(name_part, default):
    for h,i in IDX.items():
        if name_part in h: return i
    return default
C_PMID = col("PMID",1); C_JOUR = col("期刊",2); C_GRP = col("组",3)
C_AUTO = col("自动",8); C_HUM = col("人工",11)
log(f"cols: pmid={C_PMID} jour={C_JOUR} grp={C_GRP} auto={C_AUTO} hum={C_HUM}")

from collections import defaultdict
grim = defaultdict(lambda: {"true":0,"fa":0,"pass":0,"unk":0,"n":0,"j":"","g":""})
for r in body:
    pm = r[C_PMID].strip()
    if not pm: continue
    d = grim[pm]; d["n"]+=1; d["j"]=r[C_JOUR].strip(); d["g"]=r[C_GRP].strip()
    v = r[C_HUM].strip()
    a = r[C_AUTO].strip()
    if v=="1": d["true"]+=1
    elif v=="0":
        # 区分“配错n假阳”与“自动通过行照填0”
        if ("红旗" in a) or ("不可能" in a): d["fa"]+=1
        else: d["pass"]+=1
    elif v=="2": d["unk"]+=1
    else: d["unk"]+=1
log(f"papers with human check: {len(grim)}")

# ---------- 2) 金标 label/journal (gold csv 优先), 与 ria_cache(gpt) 对齐 ----------
meta = {}
for f in ["gold_withinjournal.csv","gold_withinjournal2.csv","gold_yearmatched.csv","gold_set_enriched.csv"]:
    p=os.path.join(PIL,f)
    if not os.path.exists(p): continue
    for r in csv.DictReader(open(p,encoding="utf-8-sig")):
        pm=str(r.get("pmid","")).strip()
        if pm and pm not in meta:
            lv=str(r.get("label","")).strip().lower()
            lab=1 if lv in ("1","1.0","problematic","retracted","撤稿","撤") else 0
            meta[pm]={"label":lab,"journal":(r.get("journal") or "").strip(),"year":r.get("year","")}
log(f"gold meta: {len(meta)}")

cache=json.load(open(os.path.join(PIL,"ria_cache.json"),encoding="utf-8"))
ria=defaultdict(list)
for k,v in cache.items():
    pm=k.split("#")[0]
    s=v.get("problematic_score")
    if isinstance(s,(int,float)): ria[pm].append(float(s))
ria={k:float(np.mean(v)) for k,v in ria.items()}
log(f"ria scored papers (gpt): {len(ria)}")

# ---------- 3) 组装分析集 ----------
papers=[]
for pm,d in grim.items():
    m=meta.get(pm)
    label = m["label"] if m else (1 if ("撤" in d["g"] or d["g"].lower().startswith("prob")) else 0)
    jour  = (m["journal"] if m and m["journal"] else d["j"]) or "UNK"
    if pm not in ria: continue
    denom = d["true"]+d["fa"]+d["pass"]
    if denom==0: continue
    papers.append({"pmid":pm,"label":label,"journal":jour,"ria":ria[pm],
                   "grim_rate":d["true"]/denom,"has_flag":1 if d["true"]>0 else 0,
                   "n_pairs":denom,"true":d["true"],"fa":d["fa"]})
log(f"analysis set n = {len(papers)}  (retracted {sum(p['label'] for p in papers)} / clean {sum(1-p['label'] for p in papers)})")
from collections import Counter
jc=Counter(p["journal"] for p in papers)
log("journals: "+", ".join(f"{k}:{v}" for k,v in sorted(jc.items(),key=lambda x:-x[1])))

if len(papers) < 60:
    log("!! sample too small for F3 -> KILL: INSUFFICIENT; abort"); 
    open(LOG,"w",encoding="utf-8").write("\n".join(lines)); sys.exit(0)

y=np.array([p["label"] for p in papers]); strat=np.array([p["journal"] for p in papers])
x_ria=np.array([p["ria"] for p in papers]); x_grim=np.array([p["grim_rate"] for p in papers])
x_flag=np.array([p["has_flag"] for p in papers],dtype=float)

# ---------- 4) 分层 AUC ----------
def strata_idx(strat):
    d={}
    for i,s in enumerate(strat): d.setdefault(s,[]).append(i)
    return {k:np.array(v) for k,v in d.items()}
def auc_basic(scores,labels):
    order=np.argsort(scores); r=np.empty(len(scores)); r[order]=np.arange(1,len(scores)+1)
    pos=labels==1; npos=pos.sum(); nneg=len(labels)-npos
    if npos==0 or nneg==0: return None
    return (r[pos].sum()-npos*(npos+1)/2)/(npos*nneg)
def strat_auc(scores,groups_idx=None):
    parts=[]
    for j,idx in STR.items():
        lab=y[idx]; sc=np.asarray(scores)[idx]
        if lab.sum()>0 and (1-lab).sum()>0:
            a=auc_basic(sc,lab)
            if a is not None: parts.append((a,len(idx)))
    if not parts: return None
    w=np.array([p[1] for p in parts],dtype=float)/sum(p[1] for p in parts)
    return float(np.dot(w,[p[0] for p in parts]))
STR={k:v for k,v in strata_idx(strat).items() if y[v].sum()>0 and (y[v]!=1).sum()>0}
log(f"usable strata: {len(STR)}")

a_ria=strat_auc(x_ria); a_grim=strat_auc(x_grim); a_flag=strat_auc(x_flag)
# 标准化 rank 融合(期刊内百分位)
def within_pct(v):
    out=np.zeros(len(v))
    for j,idx in STR.items():
        s=v[idx]; order=np.argsort(s); rk=np.empty(len(s)); rk[order]=np.arange(1,len(s)+1)
        out[idx]=(rk-1)/(len(s)-1) if len(s)>1 else 0.5
    return out
pct_ria=within_pct(x_ria); pct_grim=within_pct(x_grim)
a_combo=strat_auc(pct_ria+pct_grim)
a_combo_w=strat_auc(pct_ria+2*pct_grim)  # 偏向RIA的权重敏感性
log(f"stratified AUC: RIA={a_ria:.3f}  GRIM_rate={a_grim:.3f}  GRIM_binary={a_flag:.3f}  combo(rank-sum)={a_combo:.3f}")

# Spearman
def spearman(a,b):
    ra=rng.random(len(a))*0  # deterministic ranks
    def rk(x):
        o=np.argsort(x); r=np.empty(len(x)); r[o]=np.arange(len(x)); return r
    return float(np.corrcoef(rk(a),rk(b))[0,1])
rho=spearman(x_ria,x_grim)
log(f"Spearman(RIA, GRIM_rate) = {rho:.3f}")

best_single=max(a_ria,a_grim)
d_obs=a_combo-best_single

# 配对 bootstrap (整篇重采样, 保持期刊结构)
B=4000; diffs=[]
idx_all=np.arange(len(papers))
for b in range(B):
    take=rng.choice(idx_all,len(idx_all),replace=True)
    ys=y[take]; ss=strat[take]
    sd={}
    for i,s in enumerate(ss): sd.setdefault(s,[]).append(i)
    parts_best=[]; parts_combo=[]
    for s,ix in sd.items():
        ix=np.array(ix)
        if ys[ix].sum()==0 or (ys[ix]!=1).sum()==0: continue
        ar=auc_basic(x_ria[take][ix],ys[ix]); ag=auc_basic(x_grim[take][ix],ys[ix])
        if ar is None or ag is None: continue
        # 百分位融合在该子样本内重算代价高, 用全量百分位近似(论文里如实说明)
        ac=auc_basic((pct_ria+pct_grim)[take][ix],ys[ix])
        parts_best.append((max(ar,ag),len(ix))); parts_combo.append((ac,len(ix)))
    if parts_best:
        wb=np.array([p[1] for p in parts_best],float); wb/=wb.sum()
        wc=np.array([p[1] for p in parts_combo],float); wc/=wc.sum()
        diffs.append(np.dot(wc,[p[0] for p in parts_combo])-np.dot(wb,[p[0] for p in parts_best]))
diffs=np.array(diffs)
ci=np.percentile(diffs,[2.5,97.5])
log(f"paired bootstrap ΔAUC(combo - best single) = {np.mean(diffs):+.4f}  95%CI [{ci[0]:+.4f},{ci[1]:+.4f}]")

# 置换检验: 期刊内置换 GRIM, 重算 combo
def strat_auc_with(perm_grim):
    parts=[]
    for j,idx in STR.items():
        lab=y[idx]
        if lab.sum()==0 or (lab!=1).sum()==0: continue
        a=auc_basic(pct_ria[idx]+perm_grim[idx],lab)
        if a is not None: parts.append((a,len(idx)))
    w=np.array([p[1] for p in parts],float); w/=w.sum()
    return float(np.dot(w,[p[0] for p in parts]))
perm=[]
for t in range(1000):
    pg=x_grim.copy()
    for j,idx in STR.items():
        pg[idx]=rng.permutation(x_grim[idx])
    perm.append(strat_auc_with(pg))
perm=np.array(perm)
p_perm=float((np.sum(perm>=a_combo)+1)/(len(perm)+1))
log(f"permutation p (combo > RIA alone, within-journal shuffle) = {p_perm:.4f}   perm-null mean={perm.mean():.3f}")

# ---------- 5) KILL ----------
F3a = "PASS" if ci[0] > 0 else "FAIL"
F3b_sig = p_perm < 0.05
verdict = "COMPLEMENTARY" if (F3a=="PASS" and F3b_sig) else "NO-ADDITIONAL-SIGNAL"
log(f"RQ-F3a: {F3a}   RQ-F3b: perm p={p_perm:.4f} ({'sig' if F3b_sig else 'nsig'})   VERDICT: {verdict}")

# ---------- 6) 残差覆盖分析 ----------
ria_lo=[]; ria_lo_grimhit=[]
for j,idx in STR.items():
    sc=x_ria[idx]; lab=y[idx]
    med=np.median(sc[lab==1]) if lab.sum() else np.median(sc)  # 用阳性中位数作参考
    thr=np.median(sc)
    low=idx[sc<=thr]; lowpos=low[y[low]==1]
    ria_lo.extend(lowpos.tolist()); ria_lo_grimhit.extend([k for k in lowpos if x_flag[k]>0])
recall_lo = len(ria_lo_grimhit)/max(1,len(ria_lo))
log(f"RQ-F3c: RIA下半区内的撤稿论文 {len(ria_lo)} 篇, 其中 GRIM 真红旗覆盖 {len(ria_lo_grimhit)} 篇 (覆盖率 {recall_lo:.2%})")
# 对照: 同样数量随机撤稿论文被 GRIM 覆盖的基率
base_cov = x_flag[y==1].mean()
log(f"        全体撤稿论文 GRIM 红旗基率 = {base_cov:.2%}  -> 残差区覆盖{'高于' if recall_lo>base_cov else '不高于'}基率")

res={"n_papers":len(papers),"n_retracted":int(y.sum()),"strata":len(STR),
     "auc_ria":a_ria,"auc_grim_rate":a_grim,"auc_grim_binary":a_flag,"auc_combo":a_combo,
     "auc_combo_ria2x":a_combo_w,"spearman":rho,"diff_mean":float(np.mean(diffs)),
     "ci":[float(ci[0]),float(ci[1])],"perm_p":p_perm,"F3a":F3a,"verdict":verdict,
     "residual_cover":{"n_in_low_ria_retracted":len(ria_lo),"grim_covered":len(ria_lo_grimhit),
                       "cover_rate":recall_lo,"base_rate":float(base_cov)},
     "model":"gpt-5.4 RIA (ria_cache) x GRIM human-verified (877 rows/154 papers)"}
json.dump(res,open(OUT,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
with open(os.path.join(SFRA,"f3_papers.csv"),"w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["pmid","journal","label","ria","grim_rate","has_flag","true_flags","fa_flags","n_pairs"])
    for p in papers: w.writerow([p["pmid"],p["journal"],p["label"],round(p["ria"],3),round(p["grim_rate"],4),p["has_flag"],p["true"],p["fa"],p["n_pairs"]])
open(LOG,"w",encoding="utf-8").write("\n".join(lines))
print("DONE")

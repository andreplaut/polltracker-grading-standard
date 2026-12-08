# REV-17 check: a global race-cluster bootstrap that re-runs the whole pipeline per replicate (eq. 1 refitted, a_i and b_i
# recomputed against the resampled field, prior re-estimated), to see how much first-stage uncertainty adds to the
# within-firm race bootstrap used for Table 3. 200 replicates. Run: PYTHONHASHSEED=0 python fsboot.py
import collections,random,statistics as st,numpy as np
import pgs
from public import active
cfg=dict(pgs.CFG0,B=0)
recs0,meta=pgs.prepare(cfg)
races=collections.OrderedDict()
for r in recs0: races.setdefault(r['race'],[]).append(r)
keys=list(races)
base,_=pgs.pgs(B=0); BASE={r['pid']:r for r in base}
withn,_=pgs.pgs(); W={r['pid']:r for r in withn}
rng=random.Random(20261208); S=collections.defaultdict(list)
for b in range(200):
    rs=[]
    for j in range(len(keys)):
        k=keys[rng.randrange(len(keys))]
        rs+=[dict(x,race=f"{k}#{j}") for x in races[k]]
    pgs.expected_model(rs,cfg); pgs.adjust(rs,cfg)
    F,H=pgs.firm_inputs(rs,meta,cfg); P=pgs.estimate_prior(F,cfg,boot=False); K=P['K']
    T=pgs.transparency(meta,cfg); tm=st.mean(T.values())
    for pid,f in F.items():
        mu=float(f['x']@P['beta']); tt=cfg['TCOEF']*(T[pid]-tm) if pid in T else 0.0
        S[pid].append((f['raw']*f['neff']+mu*K)/(f['neff']+K)-tt)
act=active(); t3=[k for k in act if k in BASE and BASE[k]['status'] in ('full','provisional')]
for s in ('full','provisional'):
    ks=[k for k in t3 if BASE[k]['status']==s]
    g=[np.percentile(S[k],90)-np.percentile(S[k],10) for k in ks]; w=[W[k]['hi']-W[k]['lo'] for k in ks]
    print(s,len(ks),'median 80%% width: global race bootstrap %.2f, within-firm race bootstrap + prior draws (Table 3) %.2f'%(st.median(g),st.median(w)))

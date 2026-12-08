# One-at-a-time sensitivity of grades and bands to each hand-set constant (REV-19) and to the error unit (REV-31),
# membership (REV-26, REV-45), bias netting (REV-28), sample-size imputation (REV-25), survivorship of the baseline
# poll set (REV-20) and the 2024 question-averaging rule (REV-43). The prior is re-estimated under every alternative.
# Compared with the v0.2 primary specification on the active graded firms of Table 3.
# Run: PYTHONHASHSEED=0 python sens.py
import collections,statistics as st,numpy as np
import pgs
from public import active,dname
from oos import spear
ALTS=[
 ('Prior: hand-set (v0.1: K=15, eq. 6 coefficients)',dict(prior='hand')),
 ('Prior: estimated mean, K=15',dict(K_FIX=15.0)),
 ('Prior: estimated mean, K=4.3 (bootstrap 10th pct)',dict(K_FIX=4.30)),
 ('Prior: estimated mean, K=14.0 (bootstrap 90th pct)',dict(K_FIX=13.99)),
 ('Score = mean of direct and bootstrap median (v0.1 rule)',dict(score='avg',B=1000)),
 ('Decay 0.80',dict(DECAY=0.80)),('Decay 0.95',dict(DECAY=0.95)),('Decay 1.00 (none)',dict(DECAY=1.0)),
 ('Blend constant 1',dict(BLEND=1.0)),('Blend constant 6',dict(BLEND=6.0)),
 ('Error/bias weights 0.5/0.5',dict(WE=0.5,WB=0.5)),('Error/bias weights 1.0/0 (no bias term)',dict(WE=1.0,WB=0.0)),
 ('Floor −1',dict(FLOOR=-1.0)),('No floor',dict(FLOOR=-99.0)),
 ('Herding penalty off',dict(HERD=False)),('Herding scale 0.25',dict(H_SCALE=0.25)),('Herding scale 1.0',dict(H_SCALE=1.0)),
 ('Herding full weight at k=10',dict(H_K=10)),('Herding full weight at k=40',dict(H_K=40)),
 ('Herding expected deviation ×0.71',dict(H_EXP=0.798*0.71)),('Herding expected deviation ×1.41',dict(H_EXP=0.798*1.41)),
 ('Transparency coefficient 0',dict(TCOEF=0.0)),('Transparency coefficient 0.10',dict(TCOEF=0.10)),
 ('Membership removed from T (REV-26)',dict(T_MEMBER=False)),('Membership ignored everywhere (REV-45)',dict(MEMBER=False)),
 ('T-bar over scored firms only (REV-27)',dict(TBAR='graded')),
 ('Band threshold N=10',dict(BAND_N=10)),('Band threshold N=30',dict(BAND_N=30)),
 ('Window 14 days',dict(WINDOW=14)),('Window 28 days',dict(WINDOW=28)),
 ('Unreported n imputed as 400 (REV-25)',dict(NIMP=400)),('Unreported n imputed as 1,000',dict(NIMP=1000)),
 ('Bias netted by cycle × office (REV-28)',dict(netbias='cycle_office')),
 ('Baselines on all archive polls, incl. unmatched firms (REV-20)',dict(baseline='all')),
 ('2024: head-to-head question only (REV-43)',dict(q24='fewest')),('2024: full-field question only',dict(q24='most')),
 ('Two-party normalized margin (REV-31)',dict(unit='2p')),
]
def compare(base,rows,keys):
    R={r['pid']:r for r in rows}; ch=[]; st_ch=0; ds=[]; x=[];y=[]
    for k in keys:
        b=base[k]; r=R.get(k)
        if r is None or r['status'] in ('unrated','banned'): ch.append(k); st_ch+=1; continue
        if r['status']!=b['status']: st_ch+=1
        if r['grade']!=b['grade']: ch.append(k)
        ds.append(abs(r['score']-b['score'])); x.append(b['score']); y.append(r['score'])
    full=sum(1 for k in ch if base[k]['status']=='full'); prov=len(ch)-full
    return len(ch),full,prov,st_ch,spear(x,y),max(ds),st.mean(ds),ch
if __name__=='__main__':
    act=active()
    base_rows,bi=pgs.pgs(B=0); base={r['pid']:r for r in base_rows}
    keys=[k for k in act if k in base and base[k]['status'] in ('full','provisional')]
    nf=sum(1 for k in keys if base[k]['status']=='full')
    print('primary: firms',len(keys),'full',nf,'prov',len(keys)-nf,'K %.2f'%bi['prior']['K'])
    print('| Alternative | Firms whose grade or band changes (of %d) | Full grades changed (of %d) | Bands changed (of %d) | Status changes | Spearman ρ with primary scores | Mean |Δscore| | Max |Δscore| | Estimated K |'%(len(keys),nf,len(keys)-nf))
    print('|---|---|---|---|---|---|---|---|---|')
    detail={}
    for lab,kw in ALTS:
        rows,info=pgs.pgs(**({'B':0} | kw))
        n,fu,pr,sc,rho,mx,mn,ch=compare(base,rows,keys); K=info['prior']['K']
        print(f"| {lab} | {n} ({100*n/len(keys):.0f}%) | {fu} | {pr} | {sc} | {rho:.3f} | {mn:.3f} | {mx:.2f} | {K:.2f} |")
        detail[lab]=[(dname(k),base[k]['grade'],{r['pid']:r for r in rows}.get(k,{}).get('grade','–')) for k in ch]
    print()
    for lab in ('Prior: hand-set (v0.1: K=15, eq. 6 coefficients)','Two-party normalized margin (REV-31)','Membership ignored everywhere (REV-45)','Baselines on all archive polls, incl. unmatched firms (REV-20)','Error/bias weights 1.0/0 (no bias term)'):
        print(lab,':',detail[lab])

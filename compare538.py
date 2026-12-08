# REV-03: compare PGS v0.2 scores with 538's 2023 pollster ratings data (538/ABC News, CC BY 4.0).
# dl538/r2023.csv is 538's 2023 poll-level ratings file (polls 1998-2022 with each poll's "advanced plus-minus");
# it does not contain the published letter grades, so the 538 measure used here is each firm's mean advanced
# plus-minus (lower = better), plain and decay-weighted (0.9 per year before 2022). Run: PYTHONHASHSEED=0 python compare538.py
import csv,collections,statistics as st,numpy as np
import pgs
from match import match
from oos import spear,wpear
from public import active,dname
A=collections.defaultdict(list)
for r in csv.DictReader(open('dl538/r2023.csv')):
    m=match(r['pollster'],pgs.idx,pgs.ids)
    if not m: continue
    try: A[pgs.canon(m)].append((int(r['year']),float(r['advancedplusminus'])))
    except ValueError: pass
apm={k:st.mean(v for _,v in xs) for k,xs in A.items()}
apmw={k:sum(0.9**(2022-y)*v for y,v in xs)/sum(0.9**(2022-y) for y,_ in xs) for k,xs in A.items()}
rows,info=pgs.pgs(B=0); P={r['pid']:r for r in rows}
old,_=pgs.pgs(B=0,cutoff=2024,ref=2022); O={r['pid']:r for r in old}   # PGS v0.2 on 1998-2022 polls only (same window as 538 2023)
act=active()
def block(label,keys,src):
    x=[P[k]['score'] for k in keys]; y=[src[k] for k in keys]
    print(f"{label}: firms {len(keys)}  Spearman {spear(x,y):.3f}  Pearson {np.corrcoef(x,y)[0,1]:.3f}")
graded=[k for k in P if P[k]['status'] in ('full','provisional') and k in apm and len(A[k])>=5]
t3=[k for k in graded if k in act]
full=[k for k in t3 if P[k]['status']=='full']
print('538 firms matched with >=5 polls in r2023:',sum(1 for k in A if len(A[k])>=5))
for lab,src in (('mean APM',apm),('decay-weighted APM',apmw)):
    print('--',lab)
    block(' all graded firms (incl. inactive)',graded,src); block(' Table 3 firms',t3,src); block(' Table 3 full grades',full,src)
    kk=[k for k in graded if k in O and O[k]['status'] in ('full','provisional')]
    x=[O[k]['score'] for k in kk]; y=[src[k] for k in kk]
    print(f"  PGS v0.2 fitted on 1998-2022 polls only vs 538: firms {len(kk)} Spearman {spear(x,y):.3f}")
# tertile cross-tab, Table 3 firms
def terc(keys,f):
    s=sorted(keys,key=f); n=len(s); return {k:(0 if i<n/3 else 1 if i<2*n/3 else 2) for i,k in enumerate(s)}
a=terc(t3,lambda k:P[k]['score']); b=terc(t3,lambda k:apm[k])
ct=collections.Counter((a[k],b[k]) for k in t3)
print('\nTertile cross-tab (rows PGS best/middle/worst third; cols 538 mean APM best/middle/worst third), Table 3 firms:')
for i in range(3): print('  ',[ct[(i,j)] for j in range(3)])
print('same tertile',sum(ct[(i,i)] for i in range(3)),'of',len(t3),'; opposite extremes',ct[(0,2)]+ct[(2,0)])
# largest disagreements in rank
rp={k:i for i,k in enumerate(sorted(t3,key=lambda k:P[k]['score']))}; ra={k:i for i,k in enumerate(sorted(t3,key=lambda k:apm[k]))}
print('\nLargest rank disagreements (Table 3 firms; rank 0 = best):')
print('| Pollster | PGS grade | PGS score | PGS rank | 538 mean APM | 538 rank | 538 polls | PGS 1998-2022 score | Polls 2024-26 | adj. error ā | |b̄| | prior μ | data weight | member |')
for k in sorted(t3,key=lambda k:-abs(rp[k]-ra[k]))[:12]:
    r=P[k]; o=O.get(k)
    print(f"| {dname(k)} | {r['grade']} | {r['score']:.2f} | {rp[k]+1} | {apm[k]:.2f} | {ra[k]+1} | {len(A[k])} | {o['score'] if o else float('nan'):.2f} | {sum(1 for c in r['cycles'] if c>=2024) and sum(1 for x in info['recs'] if x['pid']==k and x['cycle']>=2024)} | {r['adjE']:.2f} | {r['absB']:.2f} | {r['prior']:.2f} | {r['wdata']:.2f} | {r['aapor']} |")

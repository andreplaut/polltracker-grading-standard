# REV-03 (replaces the stand-in in compare538.py): compare PGS v0.2 with FiveThirtyEight's PUBLISHED pollster ratings
# (538/ABC News, CC BY 4.0), copied into dl538/:
#   pollster-ratings.csv          2023 release (2014-2023 method): "538 Grade", Predictive Plus-Minus (PPM; lower = better)
#   pollster-ratings-combined.csv 2024 release (2024-onward method): numeric_grade (0.5-3; higher = better), POLLSCORE (lower = better)
# Firms are matched by 538 pollster_rating_id: each id is mapped to a PGS firm through the 538 poll rows (raw_polls.csv and the
# 2024 poll files) that PGS itself matched by name. Also adds both releases as predictors to the out-of-sample test.
# Run: PYTHONHASHSEED=0 python compare538_pub.py
import csv,json,collections,statistics as st,numpy as np
import pgs, oos
from match import match
from public import active,dname
D='dl538/'
# ---- rating id -> PGS firm
vote=collections.defaultdict(collections.Counter)
for r in csv.DictReader(open('dl538/raw_polls.csv')):
    m=match(r['pollster'],pgs.idx,pgs.ids)
    if m: vote[r['pollster_rating_id']][pgs.canon(m)]+=1
for p in json.load(open('s24/polls24.json')):
    m=match(p['rating_name'] or p['pollster'],pgs.idx,pgs.ids)
    if m and p['rating_id']: vote[p['rating_id']][pgs.canon(m)]+=1
rid2pid={k:c.most_common(1)[0][0] for k,c in vote.items()}
def num(x):
    try: return float(x)
    except ValueError: return None
R23={};R24={}
for r in csv.DictReader(open(D+'pollster-ratings.csv')):
    pid=rid2pid.get(r['Pollster Rating ID'])
    if pid: R23.setdefault(pid,[]).append(dict(grade=r['538 Grade'],ppm=num(r['Predictive Plus-Minus']),n=int(r['Polls Analyzed']),banned=r['Banned by 538']=='yes',name=r['Pollster']))
for r in csv.DictReader(open(D+'pollster-ratings-combined.csv')):
    pid=rid2pid.get(r['pollster_rating_id'])
    if pid: R24.setdefault(pid,[]).append(dict(ng=num(r['numeric_grade']),ps=num(r['POLLSCORE']),n=int(r['number_polls_pollster_total']),inactive=r['inactive']=='TRUE',name=r['pollster']))
# Several 538 ids can map to one PGS firm (merged duplicates, joint polls, or a sponsor entry such as 538's "CNN", whose polls
# SSRS conducts). Rule (Stage 4' NEW-3): prefer the 538 entry whose name is the firm's own Polltracker name (case-insensitive);
# if no entry has that name, keep the entry with the most polls. Earlier versions always kept the entry with the most polls,
# which substituted 538's CNN entry for SSRS's own entry in the 2024 release.
def pick(pid,v):
    own=[d for d in v if d['name'].strip().lower()==pgs.name(pid).strip().lower()]
    return max(own or v,key=lambda d:d['n'])
MANY={('2023',pgs.name(k)):[d['name'] for d in v] for k,v in R23.items() if len(v)>1}|{('2024',pgs.name(k)):[d['name'] for d in v] for k,v in R24.items() if len(v)>1}
R23={k:pick(k,v) for k,v in R23.items()}; R24={k:pick(k,v) for k,v in R24.items()}
LET=['A+','A','A−','B+','B','B−','C+','C','C−','D','F']
def lrank(g): g=g.replace('-','−'); return LET.index(g) if g in LET else None
def group(g):
    g=g.replace('-','−')
    if '/' in g: return g
    return {'A':'A range','B':'B range','C':'C range'}.get(g[0],'D/F')
spear=oos.spear
def line(label,x,y):
    return f"| {label} | {len(x)} | {spear(x,y):.2f} | {np.corrcoef(x,y)[0,1]:.2f} |" if len(x)>=5 else f"| {label} | {len(x)} | – | – |"
if __name__=='__main__':
    print('538 rating ids mapped to PGS firms:',len(rid2pid),'| 2023 release firms matched:',len(R23),'| 2024 release firms matched:',len(R24))
    for (rel,nm),v in sorted(MANY.items()): print(f'  many-to-one ({rel} release): {nm} <- {v}; kept: {(R23 if rel=="2023" else R24)[[k for k in rid2pid.values() if pgs.name(k)==nm][0]]["name"]}')
    rows,info=pgs.pgs(B=0); P={r['pid']:r for r in rows}; act=active()
    T3=[k for k in act if k in P and P[k]['status'] in ('full','provisional')]
    ALL=[k for k in P if P[k]['status'] in ('full','provisional')]
    print('\nTable D. Rank agreement of PGS v0.2 scores with published 538 ratings (signs aligned: positive = agreement)')
    print('| Comparison | Firms | Spearman | Pearson |'); print('|---|---|---|---|')
    for setlab,S in (('Table 3 firms',T3),('Table 3 full grades',[k for k in T3 if P[k]['status']=='full']),('All graded firms incl. inactive',ALL)):
        k1=[k for k in S if k in R23 and R23[k]['ppm'] is not None and not R23[k]['banned']]
        print(line(f'{setlab}: 538 2023 Predictive Plus-Minus',[P[k]['score'] for k in k1],[R23[k]['ppm'] for k in k1]))
        k2=[k for k in S if k in R23 and lrank(R23[k]['grade']) is not None and '/' not in R23[k]['grade']]
        print(line(f'{setlab}: 538 2023 letter grade (single letters only)',[P[k]['score'] for k in k2],[lrank(R23[k]['grade']) for k in k2]))
        k3=[k for k in S if k in R24 and R24[k]['ps'] is not None]
        print(line(f'{setlab}: 538 2024 POLLSCORE',[P[k]['score'] for k in k3],[R24[k]['ps'] for k in k3]))
        k4=[k for k in S if k in R24 and R24[k]['ng'] is not None]
        print(line(f'{setlab}: 538 2024 numeric grade (negated)',[P[k]['score'] for k in k4],[-R24[k]['ng'] for k in k4]))
    # PGS fitted on 1998-2022 only (same data window as the 2023 release)
    old,_=pgs.pgs(B=0,cutoff=2024,ref=2022); O={r['pid']:r for r in old}
    k1=[k for k in O if O[k]['status'] in ('full','provisional') and k in R23 and R23[k]['ppm'] is not None and not R23[k]['banned']]
    print(line('PGS v0.2 on 1998-2022 polls only vs 538 2023 PPM (all graded)',[O[k]['score'] for k in k1],[R23[k]['ppm'] for k in k1]))
    # Cross-tab, Table 3 firms with a 2023 grade
    cols=['A range','B range','C range','D/F','A/B','B/C','C/D']; rws=['A range','B range','C range','A/B','B/C','C/D']
    ct=collections.Counter((group(P[k]['grade']),group(R23[k]['grade'])) for k in T3 if k in R23)
    nmiss=sum(1 for k in T3 if k not in R23)
    print(f'\nTable E. PGS v0.2 grade (rows) vs 538 2023 letter grade (columns), Table 3 firms rated by 538 in 2023 ({sum(ct.values())}; {nmiss} Table 3 firms not in the 2023 release)')
    print('| PGS \\ 538 2023 | '+' | '.join(cols)+' | Total |'); print('|---'*(len(cols)+2)+'|')
    for r in rws: print(f'| {r} | '+' | '.join(str(ct[(r,c)]) for c in cols)+f' | {sum(ct[(r,c)] for c in cols)} |')
    full=[k for k in T3 if P[k]['status']=='full' and k in R23 and '/' not in R23[k]['grade'] and lrank(R23[k]['grade']) is not None]
    same=sum(1 for k in full if P[k]['grade']==R23[k]['grade'].replace('-','−')); within1=sum(1 for k in full if abs(lrank(P[k]['grade'])-lrank(R23[k]['grade']))<=1)
    samer=sum(1 for k in full if P[k]['grade'][0]==R23[k]['grade'][0])
    print(f'Both single-letter grades: {len(full)} firms; same letter {same}; within one step {within1}; same letter family (A/B/C) {samer}')
    print('| Pollster | PGS v0.2 | 538 2023 | 538 2023 PPM | 538 2024 numeric | 538 2024 POLLSCORE |'); print('|---|---|---|---|---|---|')
    for k in sorted(full,key=lambda k:P[k]['score']):
        a=R24.get(k,{})
        print(f"| {dname(k)} | {P[k]['grade']} ({P[k]['score']:.2f}) | {R23[k]['grade'].replace('-','−')} | {R23[k]['ppm']:.2f} | {a.get('ng') if a.get('ng') is not None else '–'} | {a.get('ps') if a.get('ps') is not None else '–'} |")
    # Notable disagreements by rank vs PPM, Table 3 firms
    kk=[k for k in T3 if k in R23 and R23[k]['ppm'] is not None]
    rp={k:i for i,k in enumerate(sorted(kk,key=lambda k:P[k]['score']))}; ra={k:i for i,k in enumerate(sorted(kk,key=lambda k:R23[k]['ppm']))}
    print(f'\nTable F. Largest disagreements (rank among {len(kk)} Table 3 firms in the 2023 release; 1 = best)')
    print('| Pollster | PGS grade (score) | PGS rank | 538 2023 grade (PPM) | 538 rank | 538 2024 numeric | 538 polls (2023) | PGS polls 2024-26 | |b̄| | partisan share | prior μ | data weight |'); print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for k in sorted(kk,key=lambda k:-abs(rp[k]-ra[k]))[:14]:
        r=P[k]; a=R24.get(k,{}); n2426=sum(1 for x in info['recs'] if x['pid']==k and x['cycle']>=2024)
        print(f"| {dname(k)} | {r['grade']} ({r['score']:.2f}) | {rp[k]+1} | {R23[k]['grade'].replace('-','−')} ({R23[k]['ppm']:.2f}) | {ra[k]+1} | {a.get('ng') if a.get('ng') is not None else '–'} | {R23[k]['n']} | {n2426} | {r['absB']:.2f} | {r['partisan']:.2f} | {r['prior']:.2f} | {r['wdata']:.2f} |")
    # ---- Out-of-sample: add published ratings as predictors (no lookahead)
    per,allp,_=oos.run(Ks=())
    for p in allp:
        a=R23.get(p['pid']); b=R24.get(p['pid'])
        p['ppm23']=a['ppm'] if (a and p['T']>=2024 and a['ppm'] is not None and not a['banned']) else None
        p['ps24']=b['ps'] if (b and p['T']>=2024 and b['ps'] is not None) else None
        p['ng24']=-b['ng'] if (b and p['T']>=2024 and b['ng'] is not None) else None
    M=['pgs_est','pgs_hand','prior_est','unshrunk','const']
    print('\nTable G. Out-of-sample: published 538 ratings as predictors, same firm-cycle pairs (MSE vs realised R_T / weighted r / Spearman ρ)')
    print('| Target, firm set | Pairs | PGS est. | PGS hand | Prior only (est.) | Unshrunk | Constant | 538 published |'); print('|---|---|---|---|---|---|---|---|')
    f=lambda v,d=2: '–' if v is None else f"{v:.{d}f}"
    for lab,key,Ts in (('538 2023 PPM',"ppm23",(2024,2026)),('538 2024 POLLSCORE','ps24',(2024,2026)),('538 2024 numeric grade (negated)','ng24',(2024,2026))):
        for Tsel in (*[(t,) for t in Ts],Ts):
            sub=[p for p in allp if p['T'] in Tsel and p[key] is not None]
            if len(sub)<5: continue
            ev=oos.evaluate(sub,M+[key]) if False else None
            y=np.array([p['R'] for p in sub]); w=np.array([p['nT'] for p in sub],float)
            cells=[]
            for m in M+[key]:
                x=np.array([p[m] for p in sub]); ok=np.ptp(x)>1e-9
                mse=(w*(x-y)**2).sum()/w.sum() if m!=key else None
                r=oos.wpear(x,y,w) if ok else None; rho=spear(x,y) if ok else None
                cells.append(f"{f(mse)} / {f(r)} / {f(rho)}" if m!=key else f"– / {f(r)} / {f(rho)}")
            print(f"| {'+'.join(map(str,Tsel))}, firms with {lab} | {len(sub)} | "+' | '.join(cells)+' |')

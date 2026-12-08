# Stage 4' (REV-19 residual, REV-29): further one-at-a-time sensitivity rows for Table 5, for the constants that sens.py
# does not vary: the letter-grade cut points, the band cut points, the n = 5,000 cap on sample size, the herding cap of 1,
# the minimum running-average size for the herding comparison, the 10% partisan threshold, the minimum record for grading,
# the 0.7/0.3 weights of the transparency index and the 100-respondent minimum. Also (REV-29) grades without 2026 results,
# all of which are civicAPI calls rather than certified returns, and without 2026 races counted below 99% reporting.
# Same comparison as sens.py (primary specification, 117 active graded firms). pgs.py is not modified: constants that are
# hard-coded there are varied by temporarily replacing the module-level function or table that holds them.
# Run: PYTHONHASHSEED=0 python sens_extra.py
import json,math,collections,contextlib
import pgs
from public import active,dname
from sens import compare

@contextlib.contextmanager
def patched(**kv):
    old={k:getattr(pgs,k) for k in kv}
    for k,v in kv.items(): setattr(pgs,k,v)
    try: yield
    finally:
        for k,v in old.items(): setattr(pgs,k,v)

def cuts_shift(d): return [(l,c+d) if c<99 else (l,c) for l,c in pgs.CUTS]
def cuts_step(w):  # B+ upper bound kept at 0; other cut points w apart
    base=[-3,-2,-1,0,1,2,3,4,5]
    return [(l,(w*b if b is not None else 99)) for l,b in zip([g for g,_ in pgs.CUTS],base+[None])]
_nn=pgs.nn
def ncap(cap): return lambda r,cfg: min(r['n'] or cfg['NIMP'],cap)
_fi=pgs.firm_inputs
def part_thr(t):
    def fi(recs,meta,cfg):
        F,H=_fi(recs,meta,cfg)
        for f in F.values(): f['x'][2]=float(f['part']>=t)
        return F,H
    return fi
def tweights(wm):
    def tr(meta,cfg):
        ref=cfg['ref']; cut=cfg['cutoff']; T={}
        for pid,m in meta.items():
            t=[(c,v) for c,v in m['transp'] if cut is None or c<cut]
            if t:
                tw=sum(cfg['DECAY']**(ref-c) for c,_ in t); meas=sum(cfg['DECAY']**(ref-c)*v for c,v in t)/tw
                T[pid]=(1-wm)*meas+wm*(10 if pgs.member_of(meta,pid,cfg) else 0)
        return T
    return tr
_prep=pgs.prepare
def drop_recs(pred):
    def prep(cfg):
        recs,meta=_prep(cfg); return [r for r in recs if not pred(r)],meta
    return prep
def regrade(rows,minp,minr):  # minimum record applied after scoring (pgs.py hard-codes 5 polls / 2 races)
    out=[]
    for r in rows:
        r=dict(r)
        if r['status']!='banned':
            if r['n']<minp or r['races']<minr: r['status'],r['grade']='unrated','–'
            elif r['neff']<pgs.CFG0['BAND_N']: r['status'],r['grade']='provisional',pgs.prov_letter(r['score'])
            else: r['status'],r['grade']='full',pgs.letter(r['score'])
        out.append(r)
    return out

if __name__=='__main__':
    act=active()
    base_rows,bi=pgs.pgs(B=0); base={r['pid']:r for r in base_rows}
    keys=[k for k in act if k in base and base[k]['status'] in ('full','provisional')]
    nf=sum(1 for k in keys if base[k]['status']=='full')
    # 2026 results: call status, reporting, fetch date (REV-29)
    # data/race_results.json (civicAPI result records from the Polltracker snapshot) holds the call status and reporting share;
    # without it, the count is skipped and the 99%-reporting row is empty.
    try: RR={x['race_id']:json.loads(x['result']) for x in json.load(open('data/race_results.json'))}
    except FileNotFoundError: RR={}; print('data/race_results.json not found: 2026 call-status count skipped')
    r26={r['race'] for r in bi['recs'] if r['cycle']==2026}
    calls=collections.Counter(RR[k]['call']['type'] if k in RR else 'missing' for k in r26)
    pr={k:RR[k]['percentReporting'] for k in r26 if k in RR}
    verified=sum(1 for k in r26 if k in RR and RR[k]['provenance'].get('verifiedBy'))
    fetched=sorted(RR[k]['provenance']['fetchedAt'][:10] for k in r26 if k in RR) or ['–']
    low={k for k,v in pr.items() if v is None or v<99}
    n26=sum(1 for r in bi['recs'] if r['cycle']==2026); nlow=sum(1 for r in bi['recs'] if r['cycle']==2026 and r['race'] in low)
    print('2026 races with qualifying polls:',len(r26),'| call status:',dict(calls),'| verifiedBy set:',verified,
          '| fetched',fetched[0],'to',fetched[-1],'| percentReporting <99:',len(low),'races,',nlow,'of',n26,'polls',
          '| min percentReporting',min((v for v in pr.values() if v is not None),default=None))
    print('primary: firms',len(keys),'full',nf,'prov',len(keys)-nf,'K %.2f'%bi['prior']['K'])
    print('| Alternative | Grades or bands changed (of %d) | Full (of %d) | Bands (of %d) | Status changes | Spearman ρ | Mean |Δ| | Max |Δ| | K | Newly graded active firms |'%(len(keys),nf,len(keys)-nf))
    print('|---|---|---|---|---|---|---|---|---|---|')
    ALTS=[
     ('Letter cut points shifted −0.15',dict(CUTS=cuts_shift(-0.15)),{},None),
     ('Letter cut points shifted +0.15',dict(CUTS=cuts_shift(0.15)),{},None),
     ('Letter steps of 0.25 (B+/B cut kept at 0)',dict(CUTS=cuts_step(0.25)),{},None),
     ('Letter steps of 0.35 (B+/B cut kept at 0)',dict(CUTS=cuts_step(0.35)),{},None),
     ('Band cut A/B–B/C at −0.3',{},dict(BAND_CUT=(-0.3,1.3)),None),
     ('Band cut A/B–B/C at +0.3',{},dict(BAND_CUT=(0.3,1.3)),None),
     ('Band cut B/C–C/D at 1.0',{},dict(BAND_CUT=(0.0,1.0)),None),
     ('Band cut B/C–C/D at 1.6',{},dict(BAND_CUT=(0.0,1.6)),None),
     ('Sample-size cap 2,000',dict(nn=ncap(2000)),{},None),
     ('Sample-size cap 10,000',dict(nn=ncap(10000)),{},None),
     ('No sample-size cap',dict(nn=ncap(10**9)),{},None),
     ('Herding cap 0.5',{},dict(H_CAP=0.5),None),
     ('Herding cap 0.25',{},dict(H_CAP=0.25),None),
     ('Herding: running average of at least 3 polls',{},dict(H_MINAVG=3),None),
     ('Herding: running average of at least 10 polls',{},dict(H_MINAVG=10),None),
     ('Partisan threshold 5%',dict(firm_inputs=part_thr(0.05)),{},None),
     ('Partisan threshold 20%',dict(firm_inputs=part_thr(0.20)),{},None),
     ('Transparency index weights 0.5/0.5',dict(transparency=tweights(0.5)),{},None),
     ('Transparency index weights 0.9/0.1',dict(transparency=tweights(0.1)),{},None),
     ('Minimum record 4 polls',{},{},(4,2)),('Minimum record 6 polls',{},{},(6,2)),('Minimum record 3 races',{},{},(5,3)),
     ('Minimum sample 200 respondents',dict(prepare=drop_recs(lambda r:r['n'] is not None and r['n']<200)),{},None),
     ('2026 results excluded (certified results only)',dict(prepare=drop_recs(lambda r:r['cycle']==2026)),{},None),
     ('2026 races below 99% reporting excluded',dict(prepare=drop_recs(lambda r:r['cycle']==2026 and r['race'] in low)),{},None),
    ]
    detail={}
    for lab,patch,kw,rec in ALTS:
        pgs._CACHE.clear()
        with patched(**patch):
            rows,info=pgs.pgs(**({'B':0}|kw))
            if rec: rows=regrade(rows,*rec)
            n,fu,pv,sc,rho,mx,mn,ch=compare(base,rows,keys)
            R={r['pid']:r for r in rows}
            newg=sum(1 for k in act if k not in keys and k in R and R[k]['status'] in ('full','provisional'))
        print(f"| {lab} | {n} | {fu} | {pv} | {sc} | {rho:.2f} | {mn:.3f} | {mx:.2f} | {info['prior']['K']:.2f} | {newg} |")
        detail[lab]=[(dname(k),base[k]['grade'],R.get(k,{}).get('grade','–')) for k in ch]
    pgs._CACHE.clear()
    print()
    # REV-21: firms carrying a herding penalty, and the firms whose grade changes without it
    H=bi['H']
    pen=sorted(((dname(p),v['herd'],v['nh'],base[p]['grade'] if p in base else '–',p in keys) for p,v in H.items() if v['herd']>0),key=lambda t:-t[1])
    print('Herding: firms with >=1 comparable poll',len(H),'| penalized',len(pen),'| penalized and graded active',sum(1 for t in pen if t[4]))
    for nm,h,k,g,a in pen: print(f'  {nm}: H={h:.3f} k={k} grade={g} active_graded={a}')
    rows,_=pgs.pgs(B=0,HERD=False); R={r['pid']:r for r in rows}
    print('Grade changes with herding omitted:',[(dname(k),base[k]['grade'],R[k]['grade'],round(base[k]['score'],2),round(R[k]['score'],2)) for k in keys if R[k]['grade']!=base[k]['grade']])
    for lab in ('2026 results excluded (certified results only)','2026 races below 99% reporting excluded','Herding cap 0.5','Sample-size cap 2,000'):
        print(lab,':',detail[lab])

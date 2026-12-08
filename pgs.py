# Polltracker Grading Standard (PGS) v0.2 (code_v2, Stage 4 revision)
# Changes from code_v1/pgs.py (v0.1):
#  * every constant is in CFG, so sensitivity runs and the out-of-sample backtest reuse one code path;
#  * the prior mean (eq. 6) and K are estimated from the data (prior='est'): a Fay-Herriot style random-effects
#    model of firm raw scores R_f on the prior flags, sampling variance sigma^2/N_f, between-firm variance tau^2 by REML,
#    K = sigma^2/tau^2. prior='hand' reproduces v0.1 (K=15; 0.25 -0.5 member +0.2 partisan +0.3 new);
#  * the bootstrap resamples races (all of a firm's polls of one race together) within firm, 1,000 draws, and adds
#    prior uncertainty by pairing each draw with a firm-level bootstrap replicate of (beta, K);
#  * the reported score is the direct estimate (v0.1 averaged it with the bootstrap median; CFG score='avg' restores that);
#  * options for the two-party normalized error unit, the full-archive baselines, training cut-offs (backtest), and
#    one-at-a-time sensitivity of every hand-set constant.
# With CFG(prior='hand', boot='poll', B=200, score='avg') the v0.1 Table 3 is reproduced exactly.
import zlib,json,csv,math,collections,statistics as st,random,copy
from datetime import date
import numpy as np
from match import build,match
SAME=json.load(open('same.json')); canon=lambda i: SAME.get(i,i)
ids=json.load(open('ourids.json')); idx=build()
ref={r['id']:r for r in json.load(open('data/pollsters.json'))}
BANNED={canon(k) for k,v in ref.items() if v['excluded']}
def name(pid): return (ref.get(pid) or {}).get('name') or ids.get(pid) or pid
CUTS=[('A+',-0.9),('A',-0.6),('A−',-0.3),('B+',0.0),('B',0.3),('B−',0.6),('C+',0.9),('C',1.2),('C−',1.5),('D',99)]
CFG0=dict(K=15.0,DECAY=0.90,WINDOW=21,BLEND=3.0,WE=0.75,WB=0.25,FLOOR=-2.0,
          H_SCALE=0.5,H_CAP=1.0,H_K=20,H_EXP=0.798,H_MINAVG=5,HERD=True,
          TCOEF=0.05,T_MEMBER=True,MEMBER=True,NIMP=600,BAND_N=20,BAND_CUT=(0.0,1.3),
          prior='est',unit='raw',baseline='matched',q24='avg',netbias='cycle',
          TBAR='all',boot='race',B=1000,prior_unc=True,score='direct',cutoff=None,ref=2026,NBOOT_PRIOR=500,K_FIX=None)
def letter(s):
    for l,c in CUTS:
        if s<=c: return l
def prov_letter(s,cut=(0.0,1.3)): return 'A/B' if s<cut[0] else ('B/C' if s<=cut[1] else 'C/D')
def grade_of(s,neff,cfg):
    return letter(s) if neff>=cfg['BAND_N'] else prov_letter(s,cfg['BAND_CUT'])
_CACHE={}
def load_all(window=21,baseline='matched'):
    """All qualifying polls (both error units), plus per-cycle membership/transparency metadata. Cached."""
    key=(window,baseline)
    if key in _CACHE: return _CACHE[key]
    recs=[]
    P26=json.load(open('polls26.json'))
    fs=lambda p:(p['fieldStart'] or p['fieldEnd'],p['fieldEnd'])
    dup=set()
    for i,p in enumerate(P26):
        if p['src']=='nyt': continue
        for q in P26:
            if q['src']=='nyt' and q['pid']==p['pid'] and q['race']==p['race'] and fs(q)[0]<=fs(p)[1] and fs(p)[0]<=fs(q)[1]:
                dup.add(i); break
    P26=[p for i,p in enumerate(P26) if i not in dup]
    for p in P26:
        if p['aL'] is None or p['aR'] is None: continue
        ed=date.fromisoformat(p['electionDate']); s=date.fromisoformat(p['fieldStart'] or p['fieldEnd']); e=date.fromisoformat(p['fieldEnd'])
        mid=s+(e-s)/2; days=(ed-mid).days
        if not 0<=days<=window: continue
        if p['n'] is not None and p['n']<100: continue
        rt={'senate':'Sen','governor':'Gov','house':'House'}.get(p['cat'],'Other')
        dr=p['lParty']=='democrat' and p['rParty']=='republican'
        e2=100*(p['L']-p['R'])/(p['L']+p['R'])-100*(p['aL']-p['aR'])/(p['aL']+p['aR'])
        recs.append(dict(pid=canon(p['pid']),matched=True,race=p['race'],cycle=2026,rt=rt,days=days,e_raw=(p['L']-p['R'])-(p['aL']-p['aR']),e_2p=e2,
            e_q={},n=p['n'],dr=dr,partisan=bool(p['partisan']),avgM=p['avgM'],avgN=p['avgN'],mp=p['L']-p['R']))
    meta=collections.defaultdict(lambda:{'aapor':set(),'transp':[]})
    E24={(x['poll_id'],x['race_id']):x for x in json.load(open('s24/ext24.json'))}
    for src,r in [*(('538',r) for r in csv.DictReader(open('dl538/raw_polls.csv'))),*(('24',r) for r in csv.DictReader(open('s24/raw_polls_2024.csv')))]:
        m=match(r['pollster'],idx,ids)
        if m: pid=canon(m)
        elif baseline=='all': pid='unmatched:'+r['pollster']
        else: continue
        if m:
            if r['aapor_roper']=='TRUE': meta[pid]['aapor'].add(int(r['cycle']))
            try: meta[pid]['transp'].append((int(r['cycle']),float(r['transparency_score'])))
            except ValueError: pass
        if int(r['cycle'])<1998 or int(r['cycle'])>2024 or r['type_simple'].split('-')[1]!='G' or int(r['time_to_election'])>window: continue
        try: mp=float(r['margin_poll']); ma=float(r['margin_actual']); n=float(r['samplesize']) if r['samplesize'] not in ('','NA') else None
        except ValueError: continue
        if n is not None and n<100: continue
        rt={'Pres':'Pres','Sen':'Sen','Gov':'Gov','House':'House'}[r['type_simple'].split('-')[0]]
        if r['type_simple']=='House-G-US': rt='Generic'
        dr=r['cand1_party']=='DEM' and r['cand2_party']=='REP'
        eq={}
        if src=='538':
            c1,c2,a1,a2=(float(r[k]) for k in ('cand1_pct','cand2_pct','cand1_actual','cand2_actual'))
            e2=100*(c1-c2)/(c1+c2)-100*(a1-a2)/(a1+a2)
        else:
            x=E24[(r['poll_id'],r['race_id'])]
            e2=100*(x['pa']-x['pb'])/(x['pa']+x['pb'])-100*(x['aa']-x['ab'])/(x['aa']+x['ab'])
            eq={'fewest':x['m_fewest']-ma,'most':x['m_most']-ma,'nq':x['nq']}
        recs.append(dict(pid=pid,matched=bool(m),race=('538-'+r['race_id']) if src=='538' else r['race_id'],cycle=int(r['cycle']),rt=rt,days=int(r['time_to_election']),
            e_raw=mp-ma,e_2p=e2,e_q=eq,n=n,dr=dr,partisan=r['partisan'] not in ('NA',''),avgM=None,avgN=0,mp=mp))
    _CACHE[key]=(recs,meta)
    return recs,meta
def prepare(cfg):
    recs,meta=load_all(cfg['WINDOW'],cfg['baseline'])
    cut=cfg['cutoff']
    out=[]
    for r in recs:
        if cut is not None and r['cycle']>=cut: continue
        x=dict(r)
        x['e']=r['e_2p'] if cfg['unit']=='2p' else r['e_raw']
        if cfg['q24']!='avg' and r['e_q']: x['e']=r['e_q'][cfg['q24']]
        out.append(x)
    return out,meta
def nn(r,cfg): return min(r['n'] or cfg['NIMP'],5000)
def expected_model(recs,cfg=CFG0,full=False):
    rts=sorted({r['rt'] for r in recs}); cyc=sorted({r['cycle'] for r in recs})
    def feats(r):
        sd=100/math.sqrt(nn(r,cfg))
        return [1.0]+[1.0 if r['rt']==t else 0.0 for t in rts[1:]]+[1.0 if r['cycle']==c else 0.0 for c in cyc[1:]]+[math.sqrt(r['days']),sd]
    X=np.array([feats(r) for r in recs]); y=np.array([abs(r['e']) for r in recs])
    beta,*_=np.linalg.lstsq(X,y,rcond=None)
    fit=X@beta
    for r,f in zip(recs,fit): r['E']=float(f)
    names=['const']+rts[1:]+[str(c) for c in cyc[1:]]+['sqrt_days','sampling_sd']
    out=dict(zip(names,[round(float(b),3) for b in beta]))
    if full:  # REV-22: race-clustered (CR1) standard errors, R^2, non-positive fitted values
        res=y-fit; XtXi=np.linalg.inv(X.T@X); G=collections.defaultdict(lambda:np.zeros(X.shape[1]))
        for i,r in enumerate(recs): G[r['race']]+=X[i]*res[i]
        meat=sum(np.outer(g,g) for g in G.values()); nC=len(G); n,k=X.shape
        V=XtXi@meat@XtXi*(nC/(nC-1))*((n-1)/(n-k)); se=np.sqrt(np.diag(V))
        r2=1-res.var()/y.var()
        return dict(coef=dict(zip(names,beta.tolist())),se=dict(zip(names,se.tolist())),n=n,clusters=nC,r2=float(r2),nonpos=int((fit<=0).sum()))
    return out
def adjust(recs,cfg):
    byr=collections.defaultdict(list); cm=collections.defaultdict(list)
    keyf=(lambda r:r['cycle']) if cfg['netbias']=='cycle' else (lambda r:(r['cycle'],r['rt']))
    for r in recs:
        if r['dr']: cm[keyf(r)].append(r['e'])
    cyc_only=collections.defaultdict(list)
    for r in recs:
        if r['dr']: cyc_only[r['cycle']].append(r['e'])
    cmean={c:st.mean(v) for c,v in cm.items()}
    if cfg['netbias']!='cycle':  # cycle x office, pooled toward the cycle mean with weight n/(n+20)
        cmean={k:(len(v)*st.mean(v)+20*st.mean(cyc_only[k[0]]))/(len(v)+20) for k,v in cm.items()}
    B=cfg['BLEND']; ref=cfg['ref']
    for r in recs: r['exc']=abs(r['e'])-r['E']; r['eb']=r['e']-cmean.get(keyf(r),0.0); byr[r['race']].append(r)
    for race,xs in byr.items():
        firms={x['pid'] for x in xs}
        for x in xs:
            o=[y for y in xs if y['pid']!=x['pid']]; m=len(firms)-1
            if o:
                ow=[nn(y,cfg) for y in o]
                rel=x['exc']-sum(w*y['exc'] for w,y in zip(ow,o))/sum(ow)
                relb=x['e']-sum(w*y['e'] for w,y in zip(ow,o))/sum(ow)
            else: rel=relb=0.0
            x['adjE']=(m*rel+B*x['exc'])/(m+B) if (m+B)>0 else rel
            x['adjB']=((m*relb+B*x['eb'])/(m+B)) if x['dr'] else None
            x['w']=cfg['DECAY']**(ref-x['cycle'])
def herding(recs,cfg):
    out=collections.defaultdict(list)
    if not cfg['HERD']: return {}
    for x in recs:
        if x['cycle']!=2026 or x['avgM'] is None or (x['avgN'] or 0)<cfg['H_MINAVG']: continue
        sd=100/math.sqrt(nn(x,cfg)); out[x['pid']].append((abs(x['mp']-x['avgM']),cfg['H_EXP']*sd))
    res={}
    for pid,v in out.items():
        actual=st.mean(a for a,_ in v); mn=st.mean(b for _,b in v)
        pen=min(cfg['H_CAP'],cfg['H_SCALE']*max(0.0,mn-actual))*min(1.0,len(v)/cfg['H_K'])
        res[pid]=dict(adpa=actual,minexp=mn,nh=len(v),herd=pen)
    return res
def raw_of(xs,herd,cfg):
    tw=sum(x['w'] for x in xs); ae=sum(x['w']*x['adjE'] for x in xs)/tw
    bx=[x for x in xs if x['adjB'] is not None]
    ab=abs(sum(x['w']*x['adjB'] for x in bx)/sum(x['w'] for x in bx)) if bx else 0.0
    return max(cfg['FLOOR'],cfg['WE']*ae+cfg['WB']*ab+herd),ae,ab
def transparency(meta,cfg):
    ref=cfg['ref']; cut=cfg['cutoff']; T={}
    for pid,m in meta.items():
        tr=[(c,t) for c,t in m['transp'] if cut is None or c<cut]
        if tr:
            tw=sum(cfg['DECAY']**(ref-c) for c,_ in tr); meas=sum(cfg['DECAY']**(ref-c)*t for c,t in tr)/tw
            mem=member_of(meta,pid,cfg)
            T[pid]=(0.7*meas+0.3*(10 if mem else 0)) if cfg['T_MEMBER'] else meas
    return T
def member_of(meta,pid,cfg):
    if not cfg['MEMBER']: return False
    cut=cfg['cutoff']
    return any(cut is None or c<cut for c in meta[pid]['aapor']) if pid in meta else False
def race_clusters(xs):
    g=collections.OrderedDict()
    for x in xs: g.setdefault(x['race'],[]).append(x)
    return list(g.values())
def boot_var(xs,h,cfg,B=200):
    """Race-cluster bootstrap variance of a firm's raw score (used for sigma^2)."""
    cl=race_clusters(xs)
    if len(cl)<2: return None
    rng=random.Random(zlib.crc32(('v'+xs[0]['pid']).encode())&0xffffffff); v=[]
    for _ in range(B):
        s=[x for c in (rng.choice(cl) for _ in cl) for x in c]; v.append(raw_of(s,h,cfg)[0])
    return float(np.var(v,ddof=1))
def reml(R,X,v):
    """Fay-Herriot REML: R ~ N(X beta, tau2 + v). Returns tau2, beta, cov(beta), loglik curvature-based SE of tau2."""
    def ll(t2):
        V=t2+v; W=1/V; XtWX=X.T@(X*W[:,None]); b=np.linalg.solve(XtWX,X.T@(W*R)); r=R-X@b
        return -0.5*(np.sum(np.log(V))+np.linalg.slogdet(XtWX)[1]+np.sum(W*r*r)),b,np.linalg.inv(XtWX)
    grid=np.concatenate([[0.0],np.exp(np.linspace(math.log(1e-4),math.log(10),400))])
    vals=[ll(t)[0] for t in grid]; i=int(np.argmax(vals))
    lo=grid[max(i-1,0)]; hi=grid[min(i+1,len(grid)-1)]
    for _ in range(60):  # golden-section refinement
        a=lo+(hi-lo)*0.382; b=lo+(hi-lo)*0.618
        if ll(a)[0]>ll(b)[0]: hi=b
        else: lo=a
    t2=(lo+hi)/2 if i>0 else (0.0 if vals[0]>=ll((lo+hi)/2)[0] else (lo+hi)/2)
    L,b,cov=ll(t2)
    return t2,b,cov,L
PRIOR_NAMES=['const','member','partisan','new']
def firm_inputs(recs,meta,cfg):
    H=herding(recs,cfg); g=collections.defaultdict(list)
    for x in recs:
        if x['matched']: g[x['pid']].append(x)
    curr=cfg['ref']
    F={}
    for pid,xs in g.items():
        h=H.get(pid,{}).get('herd',0.0)
        raw,ae,ab=raw_of(xs,h,cfg); neff=sum(x['w'] for x in xs)
        cyc={x['cycle'] for x in xs}; part=sum(x['partisan'] for x in xs)/len(xs)
        new=min(cyc)>=curr-1 if cfg['cutoff'] is not None else cyc=={2026}
        mem=member_of(meta,pid,cfg)
        F[pid]=dict(xs=xs,h=h,raw=raw,ae=ae,ab=ab,neff=neff,cyc=cyc,part=part,new=new,mem=mem,
                    x=np.array([1.0,float(mem),float(part>=0.10),float(new)]),n=len(xs),races=len({x['race'] for x in xs}))
    return F,H
def estimate_prior(F,cfg,boot=True):
    """sigma^2 pooled from race-cluster bootstrap variances (v_f*N_f, df-weighted, firms with >=5 polls and >=3 races);
    tau^2 and beta by REML over all firms with >=2 polls; K = sigma^2/tau^2. Firm-bootstrap replicates for SEs and prior draws."""
    pids=sorted(p for p,f in F.items() if f['n']>=2)
    num=den=0.0
    for p in pids:
        f=F[p]
        if f['n']>=5 and f['races']>=3:
            vb=boot_var(f['xs'],f['h'],cfg)
            if vb is None: continue
            num+=(f['races']-1)*vb*f['neff']; den+=f['races']-1
    s2=num/den
    R=np.array([F[p]['raw'] for p in pids]); X=np.array([F[p]['x'] for p in pids]); N=np.array([F[p]['neff'] for p in pids])
    keep=X.std(0)>0; keep[0]=True  # drop a flag with no variation (e.g. 'new' in some training windows)
    Xk=X[:,keep]
    t2,b,cov,_=reml(R,Xk,s2/N)
    beta=np.zeros(4); beta[keep]=b; se=np.zeros(4); se[keep]=np.sqrt(np.diag(cov))
    est=dict(sigma2=s2,tau2=t2,K=(s2/t2 if t2>0 else float('inf')),beta=beta,se=se,nfirms=len(pids),keep=keep,draws=[])
    if boot:
        rng=np.random.default_rng(20261208)
        for _ in range(cfg['NBOOT_PRIOR']):
            ii=rng.integers(0,len(pids),len(pids)); Xi=Xk[ii]
            if np.linalg.matrix_rank(Xi)<Xk.shape[1]: continue
            t2b,bb,_,_=reml(R[ii],Xi,s2/N[ii]); bf=np.zeros(4); bf[keep]=bb
            est['draws'].append((bf,min(s2/t2b if t2b>0 else 1e6,1e6),t2b))
        Ks=np.array([d[1] for d in est['draws']]); T2=np.array([d[2] for d in est['draws']]); Bs=np.array([d[0] for d in est['draws']])
        est['boot_se']=Bs.std(0,ddof=1); est['tau2_se']=float(T2.std(ddof=1))
        est['K_q']=[float(np.percentile(Ks,q)) for q in (5,10,50,90,95)]
        est['tau2_q']=[float(np.percentile(T2,q)) for q in (5,50,95)]
    return est
def hand_prior():
    return dict(sigma2=None,tau2=None,K=15.0,beta=np.array([0.25,-0.5,0.2,0.3]),se=np.zeros(4),draws=[],nfirms=None)
def pgs(cfg=None,**kw):
    user=dict(cfg or {},**kw); cfg=dict(CFG0,**user)
    if cfg['cutoff'] is not None and 'ref' not in user: cfg['ref']=cfg['cutoff']-2  # backtest: latest training cycle is 'current'
    recs,meta=prepare(cfg)
    beta1=expected_model(recs,cfg); adjust(recs,cfg)
    F,H=firm_inputs(recs,meta,cfg)
    if cfg['prior']=='hand': P=hand_prior(); P['K']=cfg['K']
    else: P=estimate_prior(F,cfg,boot=(cfg['B']>0 and cfg['prior_unc']))
    if cfg['K_FIX'] is not None and cfg['prior']!='hand': P['K']=cfg['K_FIX']; P['draws']=[]
    K=P['K']; T=transparency(meta,cfg)
    # T-bar: v0.1 averaged over every matched firm with a 538 transparency score, including firms with no qualifying poll
    Tset=list(T.values()) if cfg['TBAR']=='all' else [T[p] for p in F if p in T]; tmean=st.mean(Tset) if Tset else 0.0
    rows=[]
    for pid,f in F.items():
        mu=float(f['x']@P['beta']); tterm=(cfg['TCOEF']*(T[pid]-tmean)) if pid in T else 0.0
        raw,neff=f['raw'],f['neff']
        direct=(raw*neff+mu*K)/(neff+K)-tterm
        bs=[]
        if cfg['B']>0:
            rng=random.Random(zlib.crc32(pid.encode())&(0xffff if cfg['boot']=='poll' else 0xffffffff))
            cl=race_clusters(f['xs']); dr=P['draws'] if (cfg['prior_unc'] and P['draws']) else None
            for bi in range(cfg['B']):
                if cfg['boot']=='poll': s=[rng.choice(f['xs']) for _ in f['xs']]
                else: s=[x for c in (rng.choice(cl) for _ in cl) for x in c]
                r2,_,_=raw_of(s,f['h'],cfg); n2=sum(x['w'] for x in s)
                if dr: bb,Kb,_=dr[bi%len(dr)]; mub=float(f['x']@bb)
                else: Kb,mub=K,mu
                bs.append((r2*n2+mub*Kb)/(n2+Kb)-tterm)
            bs.sort()
        if bs:
            q=lambda p: bs[min(len(bs)-1,int(round(p*(len(bs)-1))))] if cfg['boot']!='poll' else bs[int(p*200)]
            med=bs[len(bs)//2]; lo,hi=(bs[20],bs[180]) if cfg['boot']=='poll' and cfg['B']==200 else (q(0.1),q(0.9))
        else: med,lo,hi=direct,None,None
        final=(direct+med)/2 if cfg['score']=='avg' else direct
        # Empirical Bayes posterior interval for the firm's true score (alternative to the bootstrap interval of the estimate):
        # Var = sigma^2/(N+K) (posterior variance under the fitted model) + variance of the shrunk estimate over prior-parameter draws.
        if P.get('sigma2'):
            dd=P['draws'] or [(P['beta'],K,None)]
            sh=[(raw*neff+float(f['x']@bb)*Kb)/(neff+Kb) for bb,Kb,_ in dd]
            psd=math.sqrt(st.mean(P['sigma2']/(neff+Kb) for _,Kb,_ in dd)+(np.var(sh) if len(sh)>1 else 0.0))
            plo,phi=final-1.2816*psd,final+1.2816*psd
        else: psd=plo=phi=None
        prior_only=mu-tterm
        if pid in BANNED: status,gr='banned','X'  # excluded for a reason other than fabrication (paper §4.6)
        elif f['n']<5 or f['races']<2: status,gr='unrated','–'
        elif neff<cfg['BAND_N']: status,gr='provisional',prov_letter(final,cfg['BAND_CUT'])
        else: status,gr='full',letter(final)
        gold=(status=='full' and letter(final) in ('A+','A','A−') and T.get(pid,0)>=8 and f['part']<0.10 and f['h']<=0.3)
        gl=lambda s: grade_of(s,neff,cfg)
        rng_gr=(gl(lo),gl(hi)) if lo is not None else None
        pmode=(sum(1 for s in bs if gl(s)==gl(final))/len(bs)) if bs else None
        rows.append(dict(pid=pid,name=name(pid),score=final,direct=direct,med=med,lo=lo,hi=hi,grade=gr,status=status,neff=neff,n=f['n'],races=f['races'],
            raw=raw,adjE=f['ae'],absB=f['ab'],herd=f['h'],aapor=f['mem'],transp=T.get(pid),tterm=tterm,partisan=f['part'],new=f['new'],prior=mu,
            prior_only=prior_only,prior_only_grade=gl(prior_only),wdata=neff/(neff+K),gold=gold,cycles=sorted(f['cyc']),last=max(f['cyc']),
            n26=sum(1 for x in f['xs'] if x['cycle']==2026),grange=rng_gr,pmode=pmode,post_sd=psd,post_lo=plo,post_hi=phi,
            post_grange=(gl(plo),gl(phi)) if plo is not None else None))
    return rows,dict(eq1=beta1,prior=P,tmean=tmean,nT=len(Tset),H=H,cfg=cfg,recs=recs)
if __name__=='__main__':
    rows,info=pgs(B=0); P=info['prior']
    print('prior',{k:(round(v,3) if isinstance(v,float) else v) for k,v in P.items() if k in('sigma2','tau2','K','nfirms')},dict(zip(PRIOR_NAMES,np.round(P['beta'],3))),dict(zip(PRIOR_NAMES,np.round(P['se'],3))))
    print(collections.Counter(r['status'] for r in rows)); print(collections.Counter(r['grade'] for r in rows))

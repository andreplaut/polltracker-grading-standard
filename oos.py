# Out-of-sample (rolling-origin) backtest, REV-06. Run: PYTHONHASHSEED=0 python oos.py
# For each target cycle T, every predictor uses only polls from cycles before T (eq. 1, baselines, prior, membership and
# transparency are all refitted on the training data). The outcome is each firm's realised performance in cycle T,
# computed from polls of cycles <= T: R_T = 0.75*mean(a_i) + 0.25*|mean(b_i)| (no herding term) and, separately, mean(a_i).
import sys,csv,collections,math,statistics as st
import numpy as np
import pgs
from match import match
TARGETS=[2018,2020,2022,2024,2026]
MIN_T=3   # minimum polls by the firm in the target cycle
def wpear(x,y,w):
    x,y,w=map(np.asarray,(x,y,w)); w=w/w.sum(); mx=(w*x).sum(); my=(w*y).sum()
    return float((w*(x-mx)*(y-my)).sum()/math.sqrt((w*(x-mx)**2).sum()*(w*(y-my)**2).sum()))
def rank(a):
    a=np.asarray(a); o=a.argsort(); r=np.empty(len(a)); r[o]=np.arange(len(a))
    for v in set(a.tolist()):  # average ties
        m=a==v
        if m.sum()>1: r[m]=r[m].mean()
    return r
def spear(x,y): return wpear(rank(x),rank(y),np.ones(len(x)))
def apm538():
    """Mean 538 advanced plus-minus per matched firm, from 538's 2023 poll-level ratings file (data through 2022)."""
    ids=pgs.ids; d=collections.defaultdict(list)
    for r in csv.DictReader(open('dl538/r2023.csv')):
        m=match(r['pollster'],pgs.idx,ids)
        if not m: continue
        try: d[pgs.canon(m)].append((int(r['year']),float(r['advancedplusminus'])))
        except ValueError: pass
    return d
def outcome(T):
    rows,info=pgs.pgs(cutoff=(None if T==2026 else T+1),ref=T,prior='hand',B=0,HERD=False)
    out=collections.defaultdict(list)
    for x in info['recs']:
        if x['cycle']==T and x['matched']: out[x['pid']].append(x)
    res={}
    for pid,xs in out.items():
        ae=st.mean(x['adjE'] for x in xs); bx=[x['adjB'] for x in xs if x['adjB'] is not None]
        ab=abs(st.mean(bx)) if bx else 0.0
        res[pid]=dict(nT=len(xs),ae=ae,R=0.75*ae+0.25*ab,mae=st.mean(abs(x['e']) for x in xs))
    return res
def predictors(T,extra=None,Ks=()):
    kw=dict(cutoff=T,B=0,**(extra or {}))
    est,ie=pgs.pgs(prior='est',**kw); hand,ih=pgs.pgs(prior='hand',**kw)
    KS={k:{r['pid']:r['score'] for r in pgs.pgs(prior='est',K_FIX=k,**kw)[0]} for k in Ks}
    E={r['pid']:r for r in est}; Hd={r['pid']:r for r in hand}
    # raw MAE over training polls, decay weighted
    mae=collections.defaultdict(lambda:[0.0,0.0])
    for x in ie['recs']:
        mae[x['pid']][0]+=x['w']*abs(x['e']); mae[x['pid']][1]+=x['w']
    graded=[p for p,r in E.items() if r['status'] in ('full','provisional')]
    const=st.mean(E[p]['raw'] for p in graded)
    P={}
    for p in graded:
        P[p]=dict(pgs_est=E[p]['score'],pgs_hand=Hd[p]['score'],prior_est=E[p]['prior_only'],prior_hand=Hd[p]['prior_only'],
                  unshrunk=E[p]['raw'],raw_mae=mae[p][0]/mae[p][1],const=const,status=E[p]['status'],
                  grade_est=E[p]['grade'],grade_hand=Hd[p]['grade'],**{'K%g'%k:KS[k][p] for k in Ks})
    return P,ie['prior']
METHODS=['pgs_est','pgs_hand','prior_est','prior_hand','unshrunk','raw_mae','const']
LABEL=dict(pgs_est='PGS, estimated prior',pgs_hand='PGS, hand-set prior (v0.1)',prior_est='Prior only (estimated)',prior_hand='Prior only (hand-set)',
           unshrunk='Unshrunk raw score R',raw_mae='Raw mean absolute error',const='Constant (all firms equal)',apm538='538 2023 mean adv. plus-minus')
def evaluate(pairs,methods):
    y=np.array([p['R'] for p in pairs]); ya=np.array([p['ae'] for p in pairs]); w=np.array([p['nT'] for p in pairs],float)
    out={}
    for m in methods:
        x=np.array([p[m] for p in pairs])
        mse=float((w*(x-y)**2).sum()/w.sum()) if m not in ('raw_mae','apm538') else None
        ok=np.ptp(x)>1e-9
        cor=wpear(x,y,w) if ok else None; cora=wpear(x,ya,w) if ok else None
        sp=spear(x,y) if ok else None
        out[m]=dict(mse=mse,r=cor,r_ae=cora,rho=sp)
    return out
def boot_diff(pairs,a,b,B=2000,seed=7):
    """Paired firm-cycle bootstrap of MSE(a)-MSE(b) (negative = a better)."""
    rng=np.random.default_rng(seed); y=np.array([p['R'] for p in pairs]); w=np.array([p['nT'] for p in pairs],float)
    xa=np.array([p[a] for p in pairs]); xb=np.array([p[b] for p in pairs]); d=[]
    for _ in range(B):
        i=rng.integers(0,len(y),len(y)); ww=w[i]
        d.append(((ww*(xa[i]-y[i])**2).sum()-(ww*(xb[i]-y[i])**2).sum())/ww.sum())
    d=np.array(d); return float(np.percentile(d,5)),float(np.percentile(d,95)),float((d<0).mean())
KS=(2,4,6.25,10,15,25,40,80,160,1000)
def run(extra=None,verbose=True,Ks=KS):
    A=apm538(); allpairs=[]; per={}; priors={}
    for T in TARGETS:
        P,pr=predictors(T,extra,Ks); O=outcome(T); priors[T]=pr
        pairs=[]
        for p,v in P.items():
            if p in O and O[p]['nT']>=MIN_T:
                d=dict(v,**O[p],pid=p,T=T)
                a=[apm for y,apm in A.get(p,[])]
                d['apm538']=st.mean(a) if (a and T>=2024) else None
                pairs.append(d)
        per[T]=pairs; allpairs+=pairs
    return per,allpairs,priors
def fmt(v,n=3): return '–' if v is None else f"{v:.{n}f}".replace('-','−')
if __name__=='__main__':
    per,allp,priors=run()
    print('== Training priors by target cycle (estimated) ==')
    for T,pr in priors.items():
        print(T,'K=%.2f sigma2=%.2f tau2=%.3f'%(pr['K'],pr['sigma2'],pr['tau2']),'beta',np.round(pr['beta'],3),'firms',pr['nfirms'])
    print('\n== Per target cycle: firms, weighted MSE vs realised R_T (lower better), weighted r with R_T, Spearman rho ==')
    for T,pairs in per.items():
        ev=evaluate(pairs,METHODS)
        print(T,'firms',len(pairs),'polls',sum(p['nT'] for p in pairs))
        for m in METHODS: print('   %-30s MSE %s  r %s  r(a) %s  rho %s'%(LABEL[m],fmt(ev[m]['mse']),fmt(ev[m]['r']),fmt(ev[m]['r_ae']),fmt(ev[m]['rho'])))
    ev=evaluate(allp,METHODS)
    print('\n== Pooled 2018-2026: pairs',len(allp),'firms',len({p['pid'] for p in allp}),'==')
    for m in METHODS: print('   %-30s MSE %s  skill-vs-const %s  r %s  r(a) %s  rho %s'%(LABEL[m],fmt(ev[m]['mse']),fmt(1-ev[m]['mse']/ev['const']['mse']) if ev[m]['mse'] else '–',fmt(ev[m]['r']),fmt(ev[m]['r_ae']),fmt(ev[m]['rho'])))
    for a,b in [('pgs_est','const'),('pgs_est','prior_est'),('pgs_est','pgs_hand'),('pgs_est','unshrunk'),('pgs_hand','const'),('pgs_hand','prior_hand'),('prior_est','const')]:
        print('   dMSE %s - %s: 90%% CI [%s, %s], P(<0)=%.3f'%(a,b,*map(fmt,boot_diff(allp,a,b)[:2]),boot_diff(allp,a,b)[2]))
    print('\n== Pooled MSE as a function of K (estimated prior mean, K fixed; K=inf is prior only) ==')
    ev=evaluate(allp,['K%g'%k for k in KS])
    print('   '+'  '.join('K=%g: %s'%(k,fmt(ev['K%g'%k]['mse'])) for k in KS),' prior-only:',fmt(evaluate(allp,['prior_est'])['prior_est']['mse']),' const:',fmt(evaluate(allp,['const'])['const']['mse']))
    for mt in (5,10):
        sub=[p for p in allp if p['nT']>=mt]; ev=evaluate(sub,METHODS)
        print('\n== Robustness: firms with >=%d target polls, pairs %d =='%(mt,len(sub)))
        for m in METHODS: print('   %-30s MSE %s  r %s  rho %s'%(LABEL[m],fmt(ev[m]['mse']),fmt(ev[m]['r']),fmt(ev[m]['rho'])))
    # provisional vs full subsets (pooled)
    for s in ('full','provisional'):
        sub=[p for p in allp if p['status']==s]; ev=evaluate(sub,METHODS)
        print('\n== Pooled, training status %s: pairs %d =='%(s,len(sub)))
        for m in METHODS: print('   %-30s MSE %s  r %s  rho %s'%(LABEL[m],fmt(ev[m]['mse']),fmt(ev[m]['r']),fmt(ev[m]['rho'])))
    # 538 comparison, fair targets only (2024, 2026), common firms
    sub=[p for p in allp if p['apm538'] is not None]
    print('\n== 2024+2026 targets, firms also rated in 538 2023 file: pairs',len(sub),'==')
    ev=evaluate(sub,METHODS+['apm538'])
    for m in METHODS+['apm538']: print('   %-30s MSE %s  r %s  r(a) %s  rho %s'%(LABEL[m],fmt(ev[m]['mse']),fmt(ev[m]['r']),fmt(ev[m]['r_ae']),fmt(ev[m]['rho'])))
    for T in (2024,2026):
        s2=[p for p in sub if p['T']==T]; ev=evaluate(s2,METHODS+['apm538'])
        print('  ',T,'pairs',len(s2),' '.join('%s r=%s'%(m,fmt(ev[m]['r'])) for m in ('pgs_est','pgs_hand','unshrunk','apm538')))
    # persistence of firm-level adjusted error between consecutive even cycles (REV-06)
    rows,info=pgs.pgs(prior='hand',B=0,HERD=False)
    by=collections.defaultdict(list)
    for x in info['recs']:
        if x['matched'] and x['cycle']%2==0: by[(x['pid'],x['cycle'])].append(x['adjE'])
    print('\n== Persistence: correlation of firm mean adjusted error a in cycle t and t+2 (firms with >=3 polls in both) ==')
    X=[];Y=[];W=[]
    for t in range(1998,2026,2):
        t2=t+2 if t!=2022 else 2024
        if t==2024: t2=2026
        xs=[];ys=[];ws=[]
        for (p,c),v in by.items():
            if c==t and (p,t2) in by and len(v)>=3 and len(by[(p,t2)])>=3:
                xs.append(st.mean(v)); ys.append(st.mean(by[(p,t2)])); ws.append(2/(1/len(v)+1/len(by[(p,t2)])))
        if len(xs)>=5: print('  %d->%d firms %d r_w %s rho %s'%(t,t2,len(xs),fmt(wpear(xs,ys,ws)),fmt(spear(xs,ys))))
        X+=xs;Y+=ys;W+=ws
        if t==2024: break
    print('  pooled pairs',len(X),'r_w',fmt(wpear(X,Y,W)),'rho',fmt(spear(X,Y)))
    # Same, for the firm's signed lean relative to the other polls of the race (house effect, D-R contests only):
    # relb = e_i minus the n-weighted mean signed error of other firms' polls of the race.
    lean=collections.defaultdict(list); byrace=collections.defaultdict(list)
    for x in info['recs']: byrace[x['race']].append(x)
    for race,xs in byrace.items():
        for x in xs:
            o=[y for y in xs if y['pid']!=x['pid'] and y['dr']]
            if x['matched'] and x['dr'] and o and x['cycle']%2==0:
                ow=[pgs.nn(y,pgs.CFG0) for y in o]; lean[(x['pid'],x['cycle'])].append(x['e']-sum(w*y['e'] for w,y in zip(ow,o))/sum(ow))
    print('\n== Persistence of signed lean relative to other polls of the race (+ = more Democratic than the field) ==')
    X=[];Y=[];W=[]
    for t in range(1998,2026,2):
        t2=t+2 if t!=2024 else 2026
        xs=[];ys=[];ws=[]
        for (p,c),v in lean.items():
            if c==t and (p,t2) in lean and len(v)>=3 and len(lean[(p,t2)])>=3:
                xs.append(st.mean(v)); ys.append(st.mean(lean[(p,t2)])); ws.append(2/(1/len(v)+1/len(lean[(p,t2)])))
        if len(xs)>=5: print('  %d->%d firms %d r_w %s rho %s'%(t,t2,len(xs),fmt(wpear(xs,ys,ws)),fmt(spear(xs,ys))))
        X+=xs;Y+=ys;W+=ws
        if t==2024: break
    print('  pooled pairs',len(X),'r_w',fmt(wpear(X,Y,W)),'rho',fmt(spear(X,Y)))
    # industry-wide signed error by cycle (D-R contests), for the sign-alternation explanation
    cyc=collections.defaultdict(list)
    for x in info['recs']:
        if x['dr'] and x['cycle']%2==0: cyc[x['cycle']].append(x['e'])
    print('  mean signed error by cycle:',' '.join('%d %s'%(c,fmt(st.mean(v),1)) for c,v in sorted(cyc.items())))
    # Calibration of the pooled out-of-sample predictions (Section 5.6): n_T-weighted mean of each predictor, squared
    # level bias against the realised R_T, and the weighted slope of realised R_T on the prediction.
    print('\n== Calibration of pooled predictions (n_T-weighted): mean, squared level bias, slope of realised R_T on prediction ==')
    yv=np.array([p['R'] for p in allp]); wv=np.array([p['nT'] for p in allp],float); my=(wv*yv).sum()/wv.sum()
    print('outcome mean %.3f'%my)
    cal={}
    for m in ['pgs_est','pgs_hand','prior_est','unshrunk','const']:
        xv=np.array([p[m] for p in allp]); mx=(wv*xv).sum()/wv.sum()
        sl=(wv*(xv-mx)*(yv-my)).sum()/(wv*(xv-mx)**2).sum(); cal[m]=(mx,sl)
        print(m,'mean %.3f bias^2 %.3f slope %.3f'%(mx,(my-mx)**2,sl))
    print('pgs_est: slope %.2f; mean gap (outcome mean minus prediction mean) %.2f'%(cal['pgs_est'][1],my-cal['pgs_est'][0]))

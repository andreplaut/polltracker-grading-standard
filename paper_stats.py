# Prints the dataset, regression, prior, herding and cycle-error numbers quoted in the paper (v0.2 primary specification).
# Run from this folder: PYTHONHASHSEED=0 python paper_stats.py
import collections, statistics as st, math, numpy as np, pgs
from public import active,dname
cfg=dict(pgs.CFG0); recs,meta=pgs.prepare(cfg)
full=pgs.expected_model(recs,cfg,full=True)
print('polls', len(recs), 'races', len({r['race'] for r in recs}), 'firms', len({r['pid'] for r in recs}))
print('polls per cycle', sorted(collections.Counter(r['cycle'] for r in recs).items()))
print('\n== Eq. (1), OLS of |e| (reference: national generic House ballot, 1998); race-clustered CR1 SEs ==')
print('n',full['n'],'race clusters',full['clusters'],'R2 %.3f'%full['r2'],'non-positive fitted values',full['nonpos'])
for k in full['coef']: print('  %-12s %7.3f  (%.3f)'%(k,full['coef'][k],full['se'][k]))
miss=collections.Counter(r['cycle'] for r in recs if r['n'] is None)
print('\nunreported sample size (n imputed as 600):',sum(miss.values()),'of',len(recs),'(%.1f%%)'%(100*sum(miss.values())/len(recs)),'by cycle',sorted(miss.items()))
for cyc in (2024, 2026):
    for rt in ('Pres', 'Sen', 'Gov', 'House', None):
        xs = [r['e'] for r in recs if r['cycle'] == cyc and r['dr'] and (rt is None or r['rt'] == rt)]
        if xs: print(cyc, rt or 'all', 'n', len(xs), 'mean signed (+ = Dem overstated)', round(st.mean(xs), 2), 'mean abs', round(st.mean(abs(x) for x in xs), 2))
q=[r for r in recs if r['e_q'] and r['e_q'].get('nq',1)>1]
print('\n2024 polls whose margin averages more than one question (REV-43):',len(q),'of',sum(1 for r in recs if r['cycle']==2024),
      '; mean |difference| head-to-head vs full-field margin %.2f'%st.mean(abs(r['e_q']['fewest']-r['e_q']['most']) for r in q) if q else '')
rows,info=pgs.pgs(); P=info['prior']
print('\n== Prior (estimated) ==')
print('firms in fit',P['nfirms'],'sigma2 %.3f'%P['sigma2'],'tau2 %.3f (firm-bootstrap SE %.3f; 5/50/95 pct %s)'%(P['tau2'],P['tau2_se'],[round(x,3) for x in P['tau2_q']]),
      'K %.2f (firm-bootstrap 5/10/50/90/95 pct %s)'%(P['K'],[round(x,2) for x in P['K_q']]))
for nm,b,se,bse in zip(pgs.PRIOR_NAMES,P['beta'],P['se'],P['boot_se']): print('  %-9s %6.3f  REML SE %.3f  firm-bootstrap SE %.3f'%(nm,b,se,bse))
print('T-bar %.3f over %d firms with a 538 transparency score; of these, %d have a qualifying poll'%(info['tmean'],info['nT'],sum(1 for r in rows if r['transp'] is not None)))
print('graded firms (any status) without a transparency score:',sum(1 for r in rows if r['status'] in('full','provisional') and r['transp'] is None))
print(collections.Counter(r['status'] for r in rows)); print(collections.Counter(r['grade'] for r in rows))
print('gold:', [r['name'] for r in rows if r['gold']])
# Herding (REV-21)
H=info['H']; act=active(); R={r['pid']:r for r in rows}
pos=sorted(((v['herd'],k) for k,v in H.items() if v['herd']>0),reverse=True)
print('\n== Herding: firms with >=1 comparable 2026 poll %d; nonzero penalty %d; graded firms with nonzero penalty %d (Table 3: %d) =='%(len(H),len(pos),
      sum(1 for h,k in pos if R[k]['status'] in('full','provisional')),sum(1 for h,k in pos if k in act and R[k]['status'] in('full','provisional'))))
print('penalties: max %.2f, mean among penalized %.2f, median %.2f; total comparable polls %d'%(pos[0][0],st.mean(h for h,_ in pos),st.median(h for h,_ in pos),sum(v['nh'] for v in H.values())))
for h,k in pos: print('  %-45s H=%.3f k=%d observed %.2f expected %.2f grade %s'%(dname(k),h,H[k]['nh'],H[k]['adpa'],H[k]['minexp'],R[k]['grade']))
ratio=[v['adpa']/v['minexp'] for v in H.values() if v['nh']>=5]
print('observed/expected deviation ratio, firms with >=5 comparable polls: n %d median %.2f, share <1: %.2f'%(len(ratio),st.median(ratio),sum(x<1 for x in ratio)/len(ratio)))
# Upward bias of |b-bar| (REV-23): expected |b-bar| for a firm with zero true bias = sqrt(2/pi)*SE(b-bar)
g=collections.defaultdict(list)
for x in info['recs']:
    if x['matched'] and x['adjB'] is not None: g[x['pid']].append(x)
eb=[]
for k,xs in g.items():
    if R.get(k,{}).get('status') in ('full','provisional') and len(xs)>=2:
        w=np.array([x['w'] for x in xs]); b=np.array([x['adjB'] for x in xs]); m=(w*b).sum()/w.sum()
        v=(w*(b-m)**2).sum()/w.sum()*(w**2).sum()/w.sum()**2*len(xs)/(len(xs)-1)
        eb.append((math.sqrt(2/math.pi)*math.sqrt(v),abs(m),R[k]['status']))
for s in ('full','provisional'):
    e=[a for a,_,t in eb if t==s]; o=[b for _,b,t in eb if t==s]
    print('|b-bar| %s: mean observed %.2f, mean expected under zero true bias %.2f (contributes %.2f to R at weight 0.25)'%(s,st.mean(o),st.mean(e),0.25*st.mean(e)))

# Builds Table 3 (t_public.md) and an extended version (t_public_ext.md) for the v0.2 primary specification,
# and prints the coverage, grade-distribution and v0.1-vs-v0.2 comparison numbers. Public outputs only
# (the private comparison table of code_v1/public.py is not built here).
# Run: PYTHONHASHSEED=0 python public.py
import json,collections,statistics as st
import pgs
SHORT={'The New York Times/Siena University':'NYT/Siena','Muhlenberg College Institute of Public Opinion':'Muhlenberg College',
 'University of California Berkeley Institute of Governmental Studies':'UC Berkeley IGS',
 'The Washington Post/George Mason University Schar School of Policy and Government':'Washington Post/George Mason (Schar School)',
 'University of Texas at Tyler Center for Opinion Research':'UT Tyler',
 'University of Southern California Democracy and Fair Elections Lab':'USC Democracy and Fair Elections Lab'}
def dname(pid): n=pgs.name(pid); return SHORT.get(n,n)
def active():
    allp=[json.loads(x['data']) for x in json.load(open('data/polls.json'))]
    return collections.Counter(pgs.canon(p['pollster']['id']) for p in allp if p['fieldEnd']>='2025-06-01')
f=lambda x: f"{x:.2f}".replace('-','−')
def yrs(c): c=sorted(c); return str(c[0]) if len(c)==1 else f"{c[0]}–{c[-1]}"
def pr(r):
    a,b=r['post_grange']; return a if a==b else f"{a} to {b}"
def grange(r):
    a,b=r['grange']; return a if a==b else f"{a} to {b}"
if __name__=='__main__':
    act=active(); tot=sum(act.values())
    rows,info=pgs.pgs(); P={r['pid']:r for r in rows}; K=info['prior']['K']
    v1,_=pgs.pgs(prior='hand',boot='poll',B=200,score='avg',prior_unc=False); V1={r['pid']:r for r in v1}
    pub=[k for k in act if k in P and P[k]['status'] in ('full','provisional')]; pub.sort(key=lambda k:P[k]['score'])
    L=['| Pollster | Grade | Score (80% interval) | Effective n | Polls | Races | Cycles |','|---|---|---|---|---|---|---|']
    LX=['| Pollster | Grade | Score (80% interval) | Grades in 80% interval | P(grade) | EB posterior 80% interval | Grades in posterior interval | Data weight N/(N+K) | Prior-only grade | Effective n | Polls | Races | Cycles | v0.1 grade |','|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for k in pub:
        r=P[k]; star=' ★' if r['gold'] else ''; stale=' †' if r['last']<=2022 else ''
        L.append(f"| {dname(k)}{stale} | {r['grade']}{star} | {f(r['score'])} ({f(r['lo'])} to {f(r['hi'])}) | {r['neff']:.1f} | {r['n']} | {r['races']} | {yrs(r['cycles'])} |")
        o=V1.get(k); og=(o['grade']+(' ★' if o['gold'] else '')) if o and o['status']!='unrated' else '–'
        LX.append(f"| {dname(k)}{stale} | {r['grade']}{star} | {f(r['score'])} ({f(r['lo'])} to {f(r['hi'])}) | {grange(r)} | {r['pmode']:.2f} | {f(r['post_lo'])} to {f(r['post_hi'])} | {pr(r)} | {r['wdata']:.2f} | {r['prior_only_grade']} | {r['neff']:.1f} | {r['n']} | {r['races']} | {yrs(r['cycles'])} | {og} |")
    open('t_public.md','w').write('\n'.join(L)+'\n'); open('t_public_ext.md','w').write('\n'.join(LX)+'\n')
    def cov(fn): ks=[k for k in act if fn(k)]; return len(ks),sum(act[k] for k in ks),round(100*sum(act[k] for k in ks)/tot,1)
    print('K',round(K,3),'prior beta',[round(float(b),3) for b in info['prior']['beta']],'T-bar',round(info['tmean'],3),'n firms in T-bar',info['nT'])
    print('active firms',len(act),'polls since 2025-06-01',tot)
    print('graded',cov(lambda k:k in P and P[k]['status'] in('full','provisional')),'full',cov(lambda k:k in P and P[k]['status']=='full'),'prov',cov(lambda k:k in P and P[k]['status']=='provisional'))
    full=[k for k in pub if P[k]['status']=='full']; prov=[k for k in pub if P[k]['status']=='provisional']
    print('full grades',sorted(collections.Counter(P[k]['grade'] for k in full).items()))
    print('bands',sorted(collections.Counter(P[k]['grade'] for k in prov).items()))
    print('gold (active)',[dname(k) for k in pub if P[k]['gold']],' gold (all firms)',[dname(k) for k in P if P[k]['gold']])
    print('no poll after 2022',sum(1 for k in pub if P[k]['last']<=2022))
    print('prior-only grade = grade: provisional',sum(P[k]['prior_only_grade']==P[k]['grade'] for k in prov),'of',len(prov),'; full',sum(P[k]['prior_only_grade']==P[k]['grade'] for k in full),'of',len(full))
    print('v0.1 prior-only reproduction (provisional):',sum(V1[k]['prior_only_grade']==V1[k]['grade'] for k in prov),'of',len(prov),'; full',sum(V1[k]['prior_only_grade']==V1[k]['grade'] for k in full))
    print('data weight, provisional: min %.2f median %.2f max %.2f; full: min %.2f median %.2f'%(min(P[k]['wdata'] for k in prov),st.median(P[k]['wdata'] for k in prov),max(P[k]['wdata'] for k in prov),min(P[k]['wdata'] for k in full),st.median(P[k]['wdata'] for k in full)))
    ch=[k for k in pub if V1[k]['grade']!=P[k]['grade']]
    print('grade/band changed vs v0.1:',len(ch),'of',len(pub),'| full',sum(1 for k in ch if P[k]['status']=='full'),'| prov',sum(1 for k in ch if P[k]['status']=='provisional'))
    print('transitions',sorted(collections.Counter((V1[k]['grade'],P[k]['grade']) for k in ch).items()))
    print('gold changes: v0.1',sorted(dname(k) for k in pub if V1[k]['gold']),'v0.2',sorted(dname(k) for k in pub if P[k]['gold']))
    # interval resolution (REV-18)
    for s,ks in (('full',full),('provisional',prov)):
        w=[P[k]['hi']-P[k]['lo'] for k in ks]; w1=[V1[k]['hi']-V1[k]['lo'] for k in ks]
        span=collections.Counter(1 if P[k]['grange'][0]==P[k]['grange'][1] else 2 for k in ks)
        nlet=[]
        for k in ks:
            seq=[g for g,_ in pgs.CUTS] if s=='full' else ['A/B','B/C','C/D']
            a,b=P[k]['grange']; nlet.append(seq.index(b)-seq.index(a)+1)
        print(s,'median 80%% width v0.2 %.2f (v0.1 %.2f); mean width v0.2 %.2f (v0.1 %.2f); grades spanned: %s; median P(grade) %.2f'%(st.median(w),st.median(w1),st.mean(w),st.mean(w1),sorted(collections.Counter(nlet).items()),st.median(P[k]['pmode'] for k in ks)))
    for s,ks in (('full',full),('provisional',prov)):
        seq=[g for g,_ in pgs.CUTS] if s=='full' else ['A/B','B/C','C/D']
        nlet=[seq.index(P[k]['post_grange'][1])-seq.index(P[k]['post_grange'][0])+1 for k in ks]
        print(s,'EB posterior 80%% interval: median width %.2f; grades spanned %s'%(st.median(P[k]['post_hi']-P[k]['post_lo'] for k in ks),sorted(collections.Counter(nlet).items())))
    print('posterior widths NYT/Tyson:',[(dname(k),round(P[k]['post_hi']-P[k]['post_lo'],2)) for k in pub if 'tyson' in k or 'siena' in k])
    print('full-grade firms whose 80% interval stays within one grade:',[dname(k) for k in full if P[k]['grange'][0]==P[k]['grange'][1]])
    print('Tyson Group / NYT widths:',[(dname(k),round(P[k]['hi']-P[k]['lo'],2),round(V1[k]['hi']-V1[k]['lo'],2)) for k in pub if 'tyson' in k or k.startswith('the-new-york-times') or k=='nyt-siena'])
    print('rows',len(pub))

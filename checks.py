# Prints the reported numbers that no table script prints: the split of the 7,313 matched polls (Section 3.2), the 2024
# tracking-poll waves removed (Section 3.2), the 2026 NYT/VoteHub duplicates (Section 3.2), the effect of dropping the
# new term for firms first scored in 2024 or later (Section 4.5), and the joint-poll check (Appendix B, item 3).
# Run from this folder: PYTHONHASHSEED=0 python checks.py   (no file is written)
# Scores and grades do not depend on the bootstrap, so pgs.pgs(B=0) is used throughout for speed.
import io, json, collections, contextlib
from datetime import date
import numpy as np
import pgs
from public import active
f2=lambda x: f"{x:.2f}".replace('-','−')
act=active()
rows,info=pgs.pgs(B=0); R={r['pid']:r for r in rows}
graded=lambda r: r['status'] in ('full','provisional')
def group(pid):
    r=R[pid]
    if graded(r): return 'graded, active' if pid in act else 'graded, not active'
    return 'too few polls to grade'

print('== Section 3.2: matched polls by group (active = a poll with fieldwork ending on or after 2025-06-01) ==')
recs=[x for x in info['recs'] if x['matched']]
pc=collections.Counter(group(x['pid']) for x in recs); fc=collections.Counter(group(r['pid']) for r in rows)
print('matched polls',len(recs),'firms',len(rows))
for g in ('graded, active','graded, not active','too few polls to grade'): print(f'  {g}: {pc[g]:,} polls, {fc[g]} firms')

print('\n== Section 3.2: 2024 tracking polls (rule applied by s24/polls24.py) ==')
# Re-run s24/polls24.py in memory: its file write is captured, not made, and compared with the committed s24/polls24.json.
written={}
def _open(path,mode='r',*a,**k):
    if 'w' in mode: written[path]=io.StringIO(); return written[path]
    return open(path,mode,*a,**k)
ns={'__name__':'polls24','open':_open}; log=io.StringIO()
with contextlib.redirect_stdout(log): exec(compile(open('s24/polls24.py').read(),'s24/polls24.py','exec'),ns)
out=written['s24/polls24.json'].getvalue()
print('  polls24.py rebuilt in memory; identical to committed s24/polls24.json:',out==open('s24/polls24.json').read())
dropped=[o for waves in ns['grp'].values() for o in waves if id(o) in ns['drop']]
qual=[o for o in dropped if 0<=o['days']<=21 and (o['n'] is None or o['n']>=100)]
print('  overlapping tracking waves removed: %d in all, %d qualifying (within 21 days, n >= 100)'%(len(dropped),len(qual)))
print('  qualifying removed by tracker:',sorted(collections.Counter((o['pollster'],o['state']) for o in qual).items()))

print('\n== Section 3.2: 2026 polls in both the NYT files and VoteHub (same firm and race, overlapping field dates; NYT record kept) ==')
P26=json.load(open('polls26.json'))
fs=lambda p:(p['fieldStart'] or p['fieldEnd'],p['fieldEnd'])
def qualifies(p):
    if p['aL'] is None or p['aR'] is None: return False
    ed=date.fromisoformat(p['electionDate']); s=date.fromisoformat(p['fieldStart'] or p['fieldEnd']); e=date.fromisoformat(p['fieldEnd'])
    return 0<=(ed-(s+(e-s)/2)).days<=21 and not (p['n'] is not None and p['n']<100)
dup=[p for p in P26 if p['src']!='nyt' and any(q['src']=='nyt' and q['pid']==p['pid'] and q['race']==p['race'] and fs(q)[0]<=fs(p)[1] and fs(p)[0]<=fs(q)[1] for q in P26)]
print('  records by source',dict(collections.Counter(p['src'] for p in P26)),'| duplicates removed',len(dup),'| of which qualifying',sum(map(qualifies,dup)))
print('  qualifying 2026 polls after removal',sum(1 for x in info['recs'] if x['cycle']==2026))

print('\n== Section 4.5: dropping the new term for active graded firms first scored in 2024 or later (prior held fixed) ==')
K=info['prior']['K']; beta=info['prior']['beta']; late=[]
for r in rows:
    if r['pid'] in act and graded(r) and min(r['cycles'])>=2024:
        mu0=r['prior']-(beta[3] if r['new'] else 0)
        s0=(r['raw']*r['neff']+mu0*K)/(r['neff']+K)-r['tterm']; g0=pgs.grade_of(s0,r['neff'],info['cfg'])
        late.append(g0!=r['grade'])
        print(f"  {r['name']}: cycles {r['cycles']}, new {r['new']}, score {f2(r['score'])} -> {f2(s0)}, {r['grade']} -> {g0}")
print('  firms %d, of them new %d, grade or band changes %d'%(len(late),sum(1 for r in rows if r['pid'] in act and graded(r) and min(r['cycles'])>=2024 and r['new']),sum(late)))

print('\n== Appendix B, item 3: the six joint polls left unattributed ==')
J={'GQR Research/Public Opinion Strategies','Polling Company/Global Strategy Group','The Polling Company Inc./National Research Inc.'}
FIRMS=('Global Strategy Group','National Research','GQR')
base={r['name']:r for r in rows}
orig=pgs.match; pgs.match=lambda n,*a: None if n in J else orig(n,*a); pgs._CACHE.clear()
try: rows2,info2=pgs.pgs(B=0)
finally: pgs.match=orig; pgs._CACHE.clear()
new={r['name']:r for r in rows2}
print('  matched polls',len([x for x in info2['recs'] if x['matched']]),'(was %d); re-estimated K %.2f (was %.2f)'%(len(recs),info2['prior']['K'],K))
ch=[(n,base[n]['grade'],new.get(n,{}).get('grade')) for n in base if base[n]['pid'] in act and graded(base[n]) and new.get(n,{}).get('grade')!=base[n]['grade']]
print('  grade or band changes among active graded firms (prior re-estimated):',ch)
for n in FIRMS:
    r=new[n]
    # Score with the prior coefficients and K of the primary fit (as in Appendix B), the firm's own inputs recomputed.
    mu=float(np.array([1,float(r['aapor']),float(r['partisan']>=0.1),float(r['new'])])@beta)
    s=(r['raw']*r['neff']+mu*K)/(r['neff']+K)-r['tterm']
    print(f"  {n}: score {f2(base[n]['score'])} -> {f2(s)} (prior re-estimated: {r['score']:.3f}); member flag {base[n]['aapor']} -> {r['aapor']}; grade {base[n]['grade']} -> {pgs.grade_of(s,r['neff'],info['cfg'])}")

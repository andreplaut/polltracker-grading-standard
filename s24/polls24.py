# Extract one row per (poll, race) from 538 2024 poll files: candidate shares, averaged across the poll's
# non-hypothetical questions at its best population (lv > rv > v > a).
import csv, json, collections, sys
from datetime import date
D='d24/'
POP={'lv':0,'rv':1,'v':2,'a':3}
def d(s):
    m,dd,y=s.split('/'); return date(2000+int(y),int(m),int(dd))
out=[]
for f,off in (('pres24.csv','Pres'),('sen.csv','Sen'),('gov.csv','Gov'),('house.csv','House')):
    q=collections.defaultdict(lambda:{'ans':{},'meta':None})
    for r in csv.DictReader(open(D+f)):
        if r['cycle']!='2024' or r['stage']!='general' or r['hypothetical']=='true': continue
        if r['ranked_choice_reallocated']=='true': continue
        key=(r['poll_id'],r['state'],r['seat_name'] if off!='Pres' else '',r['question_id'])
        try: q[key]['ans'][r['candidate_name']]=(float(r['pct']),r['party'])
        except ValueError: continue
        q[key]['meta']=r
    polls=collections.defaultdict(list)
    for (pid,st,seat,qid),v in q.items(): polls[(pid,st,seat)].append(v)
    for (pid,st,seat),qs in polls.items():
        best=min(POP.get(v['meta']['population'],9) for v in qs)
        qs=[v for v in qs if POP.get(v['meta']['population'],9)==best]
        m=qs[0]['meta']
        s,e=d(m['start_date']),d(m['end_date']); ed=d(m['election_date'])
        out.append(dict(off=off,state=st or 'National',seat=seat,poll=pid,pollster=m['pollster'],display=m['display_name'],
          rating_id=m['pollster_rating_id'],rating_name=m['pollster_rating_name'],method=m['methodology'],transp=m['transparency_score'],
          n=float(m['sample_size']) if m['sample_size'] else None,pop=m['population'],partisan=m['partisan'],internal=m['internal'],
          sponsors=m['sponsors'],mid=str(s+(e-s)/2),days=(ed-(s+(e-s)/2)).days,
          questions=[v['ans'] for v in qs],
          start=str(s),end=str(e),tracking=m['tracking'].lower()=='true'))
# Tracking polls (538 rule, as used for the 1998-2022 archive): within each firm and race keep only
# non-overlapping waves, starting from the latest and walking back to the next wave that ended
# before the kept wave started.
grp=collections.defaultdict(list)
for o in out:
    if o['tracking']: grp[(o['rating_id'] or o['pollster'],o['off'],o['state'],o['seat'])].append(o)
drop=set()
for waves in grp.values():
    waves.sort(key=lambda o:(o['end'],o['start']),reverse=True); start=None
    for o in waves:
        if start is None or o['end']<start: start=o['start']
        else: drop.add(id(o))
print('tracking waves dropped as overlapping:',len(drop))
out=[o for o in out if id(o) not in drop]
json.dump(out,open('s24/polls24.json','w'))
c=collections.Counter((o['off'],o['days']<=21) for o in out); print(sorted(c.items()))

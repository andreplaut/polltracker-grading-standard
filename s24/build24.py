import csv,json,collections,re
D='d24/'
ABBR={}
def last(n):
    n=n.replace('"','').strip()
    if ',' in n: n=n.split(',')[0]
    toks=[t for t in re.split(r"[\s.]+",n) if t and t.upper() not in ('JR','SR','II','III','IV')]
    return toks[-1].lower() if toks else ''
PARTY={'DEMOCRAT':'DEM','REPUBLICAN':'REP'}
res={}  # (off,state,seat) -> list of (lastname, share, party)
def add(key,cands,tot):
    res[key]=sorted([(k,v/tot*100,p) for (k,p),v in cands.items()],key=lambda x:-x[1])
# president
nat=collections.Counter(); nattot=0; st=collections.defaultdict(collections.Counter); tot={}
for r in csv.DictReader(open(D+'pres_res.csv')):
    if r['year']!='2024': continue
    name=r['state'].title(); p=PARTY.get(r['party_simplified'],'OTH')
    st[name][(last(r['candidate']),p)]+=float(r['candidatevotes']); tot[name]=float(r['totalvotes'])
for s,c in st.items():
    add(('Pres',s,''),c,tot[s]); nat.update(c); nattot+=tot[s]
add(('Pres','National',''),nat,nattot)
# senate
sc=collections.defaultdict(collections.Counter); stt={}
for r in csv.DictReader(open(D+'sen_res.csv')):
    if r['year']!='2024' or r['stage']!='GEN': continue
    k=('Sen',r['state'].title(),r['special'])
    sc[k][(last(r['candidate']),PARTY.get(r['party_simplified'],'OTH'))]+=float(r['candidatevotes']); stt[k]=float(r['totalvotes'])
for k,c in sc.items(): add(k,c,stt[k])
hc=collections.defaultdict(collections.Counter); ht={}
for r in csv.DictReader(open(D+'house_res.tab')):
    if r['year']!='2024' or r['stage']!='GEN' or r['special']=='TRUE': continue
    dist=int(r['district']) or 1
    k=('House',r['state'].title(),f'District {dist}')
    hc[k][(last(r['candidate']),PARTY.get(r['party'],'OTH'))]+=float(r['candidatevotes']); ht[k]=float(r['totalvotes'])
for k,c in hc.items(): add(k,c,ht[k])
gov=json.load(open(D+'gov_res.json'))
gov['North Carolina']={'Josh Stein':54.9,'Mark Robinson':40.1}; gov['Utah']={'Spencer Cox':52.9,'Brian King':28.5,'Phil Lyman':13.4}; gov['Washington']={'Bob Ferguson':55.7,'Dave Reichert':44.3}
GP={'Stein':'DEM','Robinson':'REP','Braun':'REP','McCormick':'DEM','Kehoe':'REP','Quade':'DEM','Ayotte':'REP','Craig':'DEM','Cox':'REP','King':'DEM','Scott':'REP','Charlestin':'DEM','Ferguson':'DEM','Reichert':'REP','Meyer':'DEM','Ramone':'REP','Gianforte':'REP','Busse':'DEM','Armstrong':'REP','Morrisey':'REP','Williams':'DEM'}
for s,c in gov.items():
    res[('Gov',s,'')]=sorted([(last(n),v,GP.get(n.split()[-1],'OTH')) for n,v in c.items()],key=lambda x:-x[1])
P=json.load(open('s24/polls24.json'))
rows=[];skip=collections.Counter()
for p in P:
    if p['off']=='Sen':
        special='True' if 'Special' in (p['seat'] or '') or p['seat'] in ('Class I','Class II') and False else 'False'
        key=('Sen',p['state'],'True' if 'special' in (p['seat'] or '').lower() else 'False')
    elif p['off']=='House': key=('House',p['state'],p['seat'])
    else: key=(p['off'],p['state'],'')
    if key not in res: skip['nores '+p['off']]+=1; continue
    if len(res[key])<2: skip["short "+p["off"]]+=1; continue
    top=res[key][:2]; (a,sa,pa),(b,sb,pb)=top
    if pa=='REP' and pb=='DEM': (a,sa,pa),(b,sb,pb)=(b,sb,pb),(a,sa,pa)
    ms=[]
    for q in p['questions']:
        L={last(n):v[0] for n,v in q.items()}
        if a in L and b in L: ms.append(L[a]-L[b])
    if not ms: skip['nomatch '+p['off']]+=1; continue
    ts={'Pres':'Pres-G','Sen':'Sen-G','Gov':'Gov-G','House':'House-G'}[p['off']]
    rows.append(dict(poll_id=p['poll'],race_id=f"24-{key[0]}-{key[1]}-{key[2]}",cycle='2024',location=p['state'],type_simple=ts,
        pollster=p['rating_name'] or p['pollster'],pollster_raw=p['pollster'],aapor_roper='NA',methodology=p['method'],transparency_score=p['transp'] or 'NA',
        partisan=(p['partisan'] or ('internal' if p['internal']=='true' else '')) or 'NA',time_to_election=p['days'],samplesize=p['n'] if p['n'] else 'NA',
        cand1_party=pa,cand2_party=pb,margin_poll=round(sum(ms)/len(ms),2),margin_actual=round(sa-sb,2)))
print(len(rows),skip)
with open('s24/raw_polls_2024.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
import statistics as st_
for ts in ['Pres-G','Sen-G','Gov-G','House-G']:
    sub=[r for r in rows if r['type_simple']==ts and r['time_to_election']<=21]
    e=[r['margin_poll']-r['margin_actual'] for r in sub if r['cand1_party']=='DEM']
    print(ts,len(sub),'mean abs',round(st_.mean(abs(r['margin_poll']-r['margin_actual']) for r in sub),2),'D bias',round(st_.mean(e),2))

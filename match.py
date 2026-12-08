import json,re
STOP={'the','inc','llc','co','and','of','polling','poll','research','group','university','college','institute','center','survey','strategies','strategy','associates','insights','analytics','public','opinion','for','school','law','news','company','partners','marketing','market','llp','lab','polls','consulting'}
def toks(s):
    s=s.lower().replace('&',' and ').replace('/',' ')
    return [t for t in re.split(r'[^a-z0-9]+',s) if t]
def key(s): return ' '.join(t for t in toks(s) if t not in STOP) or ' '.join(toks(s))
def build():
    ids=json.load(open('ourids.json')); ref={r['id']:r for r in json.load(open('data/pollsters.json'))}
    idx={}
    for pid,name in ids.items():
        names=[name]+(json.loads(ref[pid]['aliases']) if pid in ref and ref[pid]['aliases'] else [])
        for n in names: idx.setdefault(key(n),pid); idx.setdefault(' '.join(toks(n)),pid)
    return idx
MANUAL={'The New York Times/Siena College':'nyt-siena','Marist College':'marist','Monmouth University Polling Institute':'monmouth','University of New Hampshire Survey Center':'unh','Public Policy Polling':'ppp','Beacon Research/Shaw & Co. Research':'beacon-shaw','Fox News/Beacon Research/Shaw & Co. Research':'beacon-shaw','Siena College':'siena','Susquehanna Polling & Research Inc.':'susquehanna-polling-and-research-inc','University of Massachusetts Lowell Center for Public Opinion':'umass-lowell','Christopher Newport University Wason Center for Civic Leadership':'christopher-newport-university','Rutgers University Eagleton Center for Public Interest Polling':'rutgers-eagleton','SEA Polling & Strategic Design':'sea-polling','Cole Hargrave Snodgrass & Associates':'cole-hargrave','Roanoke College Institute for Policy and Opinion Research':'roanoke-college','Reconnect Research/Roanoke College Institute for Policy and Opinion Research':'roanoke-college','Virginia Commonwealth University L. Douglas Wilder School of Government and Public Affairs':'virginia-commonwealth-university','LOC Wick':'wick','CNN':'ssrs','CNN/SSRS':'ssrs'}
def match(name,idx,ids):
    if name in MANUAL and MANUAL[name] in ids: return MANUAL[name]
    return idx.get(' '.join(toks(name))) or idx.get(key(name))
if __name__=='__main__':
    idx=build(); ids=json.load(open('ourids.json'))
    n538=json.load(open('n538.json'))
    hit=[(n,c,match(n,idx,ids)) for n,c in n538]
    print('matched',sum(1 for h in hit if h[2]),'of',len(hit))
    for n,c,m in hit[:120]: print(c, n,'->',m)

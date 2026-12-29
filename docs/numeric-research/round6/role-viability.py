from core import *
from qd6 import fitgear,M,LOCK
C=json.loads((R/'role-viability-gates.json').read_text());CONF=json.loads((R/'candidate-locked.json').read_text())
TEMPLATES['plague']=[(480,28,18,25,1.9,'plague'),(180,10,12,14,2.5,'flank')]
rows=[]
for t,e,seed,p,b in itertools.product(C['team'],C['enemies'],C['seeds'],C['pressure'],C['builds']):
    ids,prof=b.split('-')
    gear=[fitgear(t[0],M[ids[0]],prof,30),fitgear(t[1],M[ids[1]],prof,30),kit(t[2],30,'damage',1)]
    x=battle(t,e,seed,dict(LOCK,event_clock=True,enemy_hazard=True,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=CONF['special'],pressure=LOCK['pressure']*p),'adaptive',loadout=gear,pet='turtle')
    rows.append(dict(team='+'.join(t),enemy=e,seed=seed,pressure=p,build=b,support=any(r in ('body','medic') for r in t),**x))
csv_out('role-viability-raw.csv',rows)
summary=[]
for k,z in itertools.groupby(sorted(rows,key=lambda x:(x['team'],x['enemy'],x['pressure'],x['build'])),key=lambda x:(x['team'],x['enemy'],x['pressure'],x['build'])):
 a=list(z);summary.append(dict(team=k[0],enemy=k[1],pressure=k[2],build=k[3],support=a[0]['support'],win=avg(x['win'] for x in a),progress=sum(1-x['enemy_hp'] for x in a)*3600/sum(x['duration']+3 for x in a),survival=avg(x['hp_time_mean'] for x in a)))
csv_out('role-viability-summary.csv',summary)
for p in C['pressure']:
 for s in (True,False):
    a=[x for x in summary if x['pressure']==p and x['support']==s and x['win']>=.6]
    print(p,s,'viable cells',len(a),'enemies',len(set(x['enemy'] for x in a)),'teams',len(set(x['team'] for x in a)))

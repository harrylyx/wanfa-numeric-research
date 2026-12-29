from core import *
from qd6 import fitgear,M,LOCK
C=json.loads((R/'rescue-holdout.json').read_text());CONF=json.loads((R/'candidate-locked.json').read_text())
TEMPLATES['rot_guard']=[(260,17,24,28,2.0,'plague'),(200,14,40,15,2.2,'armor'),(170,10,12,16,2.5,'flank')]
rows=[]
for t,e,seed,p,b,mode in itertools.product(C['teams'],C['enemy'],C['seed'],C['pressure'],C['builds'],C['stance']):
 # F (healing) uses sustain affix choices; other mechanism uses defense to ensure genuine swap.
 gear=[fitgear(t[0],M[b[0]],'sustain' if b[0]=='F' else 'defense',30),fitgear(t[1],M[b[1]],'sustain' if b[1]=='F' else 'defense',30),kit(t[2],30,'damage',1)]
 x=battle(t,e,seed,dict(LOCK,event_clock=True,enemy_hazard=True,rescue_stance=mode,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=CONF['special'],pressure=LOCK['pressure']*p),'adaptive',loadout=gear,pet='turtle')
 rows.append(dict(team='+'.join(t),enemy=e,seed=seed,pressure=p,build=b,rescue=mode,support=any(x in ('body','medic') for x in t),**x))
csv_out('rescue-holdout-raw.csv',rows)
for p,mode,s in itertools.product(C['pressure'],C['stance'],(True,False)):
 a=[x for x in rows if x['pressure']==p and x['rescue']==mode and x['support']==s]
 groups=collections.defaultdict(list)
 for x in a:groups[(x['team'],x['enemy'],x['build'])].append(x['win'])
 print(p,mode,s,'win',avg(x['win'] for x in a),'viable cells',sum(avg(x)>=.6 for x in groups.values()),'heal actions',avg(x['heal_actions'] for x in a),'win per hour',sum(x['win'] for x in a)*3600/sum(x['duration']+3 for x in a))

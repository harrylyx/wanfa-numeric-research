from core import *
LOCK=json.loads((R/'locked-candidate.json').read_text())['params'];CONF=json.loads((R/'candidate-locked.json').read_text())
TEMPLATES['plague']=[(480,28,18,25,1.9,'plague'),(180,10,12,14,2.5,'flank')]
# Frozen new independent team/seed/stage, never used for tuning.
TEAMS=[('medic','body','summon'),('medic','thunder','poison'),('sword','array','body'),('summon','poison','thunder'),('body','medic','sword')]
ENEMIES=['plague','purge_flank','ward','healer'];SEEDS=range(60001,60017);rows=[]
for team,e,seed,(lv,q),p,k in itertools.product(TEAMS,ENEMIES,SEEDS,[(20,0),(150,2)],(1.0,1.6,2.2),('baseline','attack','heal')):
 if k=='heal' and team[0]!='medic':continue
 gear=[kit(r,lv,'damage',q) for r in team]
 x=battle(team,e,seed,dict(LOCK,event_clock=True,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=CONF['special'],pressure=LOCK['pressure']*p,rating_probe={k:6} if k!='baseline' else None,enemy_hazard=True),'adaptive',lv,lv,gear)
 rows.append(dict(team='+'.join(team),enemy=e,seed=seed,lv=lv,q=q,pressure=p,attribute=k,progress=(1-x['enemy_hp'])*3600/(x['duration']+3),**x))
csv_out('highpressure-holdout-raw.csv',rows)
base=[x for x in rows if x['attribute']=='baseline'];print('rows',len(rows))
for p in (1.,1.6,2.2):
 a=[x for x in base if x['pressure']==p];print(p,'win',avg(x['win'] for x in a),'survival',avg(x['hp_time_mean'] for x in a))
atk={(x['team'],x['enemy'],x['lv'],x['seed'],x['pressure']):x for x in rows if x['attribute']=='attack'}
groups=collections.defaultdict(list)
for x in rows:
 if x['attribute']!='heal':continue
 y=atk[(x['team'],x['enemy'],x['lv'],x['seed'],x['pressure'])]
 groups[(x['team'],x['enemy'],x['lv'],x['pressure'])].append((x['progress']/max(1,y['progress'])-1,x['hp_time_mean']-y['hp_time_mean'],x['win']-y['win'],x['healed']-y['healed'],x['overheal']-y['overheal'],x['heal_actions']-y['heal_actions'],x['heal_blocked']-y['heal_blocked']))
summary=[]
for k,a in groups.items():
 vals=tuple(avg(x[i] for x in a) for i in range(7))
 summary.append(dict(team=k[0],enemy=k[1],lv=k[2],pressure=k[3],progress=vals[0],survival=vals[1],win=vals[2],effective_heal=vals[3],overheal=vals[4],heal_action_delta=vals[5],blocked=vals[6]))
csv_out('highpressure-holdout-heal.csv',summary)
print('heal useful',sum(x['progress']>=.03 or x['survival']>=.03 or x['win']>=.03 for x in summary),'of',len(summary))
for e in ENEMIES:
 a=[x for x in summary if x['enemy']==e];best=max(a,key=lambda x:max(x['progress'],x['survival'],x['win']));print(e,best)

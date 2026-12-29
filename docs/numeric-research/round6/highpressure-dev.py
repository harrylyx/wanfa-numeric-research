from core import *
C=json.loads((R/'highpressure-dev.json').read_text());CONF=json.loads((R/'candidate-locked.json').read_text())
LOCK=json.loads((R/'locked-candidate.json').read_text())['params'];rows=[]
for m,team,e,(lv,q),seed,p,k in itertools.product(C['heal_coefficient_multipliers'],C['teams'],C['enemies'],C['stages'],C['seeds'],C['fixed_pressure'],('baseline','attack','heal')):
 if k=='heal' and team[0]!='medic':continue
 spec=dict(CONF['special']);spec['heal_point']*=m
 gear=[kit(r,lv,'damage',q) for r in team]
 x=battle(team,e,seed,dict(LOCK,event_clock=True,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=spec,pressure=LOCK['pressure']*p,rating_probe={k:6} if k!='baseline' else None),'adaptive',lv,lv,gear)
 rows.append(dict(multiplier=m,team='+'.join(team),enemy=e,lv=lv,q=q,seed=seed,pressure=p,attribute=k,progress=(1-x['enemy_hp'])*3600/(x['duration']+3),**x))
csv_out('highpressure-dev-raw.csv',rows)
for m in C['heal_coefficient_multipliers']:
 a=[x for x in rows if x['multiplier']==m]
 for p in C['fixed_pressure']:
    b=[x for x in a if x['pressure']==p and x['attribute']=='baseline'];print(m,p,'win',avg(x['win'] for x in b),'surv',avg(x['hp_time_mean'] for x in b),flush=True)
 atk={(x['team'],x['enemy'],x['lv'],x['seed'],x['pressure']):x for x in a if x['attribute']=='attack'}
 groups=collections.defaultdict(list)
 for x in a:
    if x['attribute']=='heal':
        y=atk[(x['team'],x['enemy'],x['lv'],x['seed'],x['pressure'])]
        groups[(x['team'],x['enemy'],x['lv'],x['pressure'])].append((x['progress']/max(1,y['progress'])-1,x['hp_time_mean']-y['hp_time_mean'],x['win']-y['win']))
 g=[tuple(avg(a[j] for a in z) for j in range(3)) for z in groups.values()]
 print(m,'heal useful',sum(x[0]>=.03 or x[1]>=.03 or x[2]>=.03 for x in g),'of',len(g),'max',max(x[0] for x in g),max(x[1] for x in g),max(x[2] for x in g),flush=True)

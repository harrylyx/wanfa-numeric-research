from core import *
from compare import LOCK
C=json.loads((R/'pressure-gates.json').read_text())
rows=[]
for team,e,seed,f,k in itertools.product(C['teams'],C['enemy'],C['seed'],C['pressure_multipliers'],C['traits']):
    x=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,pressure=LOCK['pressure']*f,rating_probe={k:6} if k!='none' else None),'adaptive')
    rows.append(dict(team='+'.join(team),enemy=e,seed=seed,factor=f,attribute=k,progress=(1-x['enemy_hp'])*3600/(x['duration']+3),**x))
csv_out('pressure-raw.csv',rows)
summary=[]
for k,g in itertools.groupby(sorted(rows,key=lambda x:(x['factor'],x['attribute'])),key=lambda x:(x['factor'],x['attribute'])):
 r=list(g);summary.append(dict(factor=k[0],attribute=k[1],n=len(r),win=avg([x['win'] for x in r]),progress=avg([x['progress'] for x in r]),survival=avg([x['hp_time_mean'] for x in r]),actor_taken=avg([x['actor_taken'] for x in r]),healed=avg([x['healed'] for x in r]),actor_hp=avg([x['actor_hp'] for x in r])))
csv_out('pressure-summary.csv',summary)
# local deltas relative use fixed all three enemy and team cohorts
detail=[]
for k,g in itertools.groupby(sorted(rows,key=lambda x:(x['factor'],x['team'],x['enemy'],x['attribute'])),key=lambda x:(x['factor'],x['team'],x['enemy'],x['attribute'])):
 r=list(g);detail.append(dict(factor=k[0],team=k[1],enemy=k[2],attribute=k[3],win=avg([x['win'] for x in r]),progress=avg([x['progress'] for x in r]),survival=avg([x['hp_time_mean'] for x in r]),actor_taken=avg([x['actor_taken'] for x in r]),healed=avg([x['healed'] for x in r])))
csv_out('pressure-cells.csv',detail);print('rows',len(rows))

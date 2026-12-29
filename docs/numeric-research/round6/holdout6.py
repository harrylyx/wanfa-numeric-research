from core import *
from fit6a import ATTR
C=json.loads((R/'holdout6.json').read_text());CONF=json.loads((R/'candidate-locked.json').read_text())
LOCK=json.loads((R/'locked-candidate.json').read_text())['params'];TEMPLATES.update(C['new_enemy'])
def relevant(k,r,e):
 if k=='dot':return r=='poison'
 if k=='summon':return r=='summon'
 if k=='heal':return r=='medic'
 if k=='pen':return e in ('ward_pack','purge_flank')
 return True
rows=[]
for team,e,seed,(lv,q) in itertools.product(C['teams'],C['enemy'],C['seed'],C['stages']):
 gear=[kit(r,lv,'damage',q) for r in team]
 x=battle(team,e,seed,dict(P['ordinary'],event_clock=True,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=CONF['special']),'adaptive',level=lv,anchor=lv,loadout=gear)
 rows.append(dict(team='+'.join(team),enemy=e,seed=seed,lv=lv,q=q,pressure='ordinary',attribute='baseline',progress=(1-x['enemy_hp'])*3600/(x['duration']+3),**x))
 for p in C['pressure']:
    for k in (('baseline',*ATTR) if p in C['attribute_pressure'] else ('baseline',)):
        if k not in ('baseline','attack') and not relevant(k,team[0],e):continue
        x=battle(team,e,seed,dict(LOCK,event_clock=True,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=CONF['special'],pressure=LOCK['pressure']*p,rating_probe={k:C['points']} if k!='baseline' else None),'adaptive',level=lv,anchor=lv,loadout=gear)
        rows.append(dict(team='+'.join(team),enemy=e,seed=seed,lv=lv,q=q,pressure=str(p),attribute=k,progress=(1-x['enemy_hp'])*3600/(x['duration']+3),**x))
csv_out('holdout6-raw.csv',rows)
base=[x for x in rows if x['attribute']=='baseline'];print('rows',len(rows))
for p in ('ordinary',*map(str,C['pressure'])):
 x=[z for z in base if z['pressure']==p];print(p,'wins',avg(z['win'] for z in x),'P50 win seconds',quant([z['duration'] for z in x if z['win']],.5))
atk={(x['team'],x['enemy'],x['seed'],x['lv'],x['pressure']):x for x in rows if x['attribute']=='attack'};summary=[]
for k in ATTR[1:]:
 d=collections.defaultdict(list)
 for x in rows:
    if x['attribute']!=k:continue
    y=atk[(x['team'],x['enemy'],x['seed'],x['lv'],x['pressure'])]
    d[(x['team'],x['enemy'],x['lv'],x['pressure'])].append((x['progress']/max(1,y['progress'])-1,x['hp_time_mean']-y['hp_time_mean'],x['win']-y['win']))
 g=[tuple(avg(a[i] for a in z) for i in range(3)) for z in d.values()]
 summary.append(dict(attribute=k,useful=sum(x[0]>=.03 or x[1]>=.03 or x[2]>=.03 for x in g),cells=len(g),best_progress=max(x[0] for x in g),best_survival=max(x[1] for x in g),best_win=max(x[2] for x in g)))
csv_out('holdout6-summary.csv',summary);print(summary)

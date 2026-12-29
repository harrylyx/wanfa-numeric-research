"""Deterministic specialisation exchange. Does not add budget. One marked exchange per item.
Goal is user-selected; test both appropriate and mismatched targets.
"""
from core import *
def concentrate(item,target):
 if item.lockindex>=0 or item.q<2 or target not in AFFIXES[item.slot] or len(item.affix)<2:return None
 a=list(item.affix);present=next((i for i,x in enumerate(a) if x.key==target),None)
 if present is None:
    inds=sorted(range(len(a)),key=lambda j:a[j].points)[:2]
    p=sum(a[i].points for i in inds);tier=max(a[i].tier for i in inds)
    aa=[x for i,x in enumerate(a) if i not in inds];aa.append(Affix(target,tier,p));idx=len(aa)-1
 else:
    donor=min((i for i in range(len(a)) if i!=present),key=lambda i:a[i].points)
    p=a[present].points+a[donor].points
    aa=[x if i!=present else replace(x,points=p) for i,x in enumerate(a) if i!=donor]
    idx=next(i for i,x in enumerate(aa) if x.key==target)
 if p>item.normalbudget()*.42:return None
 new=replace(item,affix=tuple(aa),lockindex=idx)
 new.check();assert abs(new.total()-item.total())<1e-7 and new.uid==item.uid and new.base==item.base
 return new
def run():
 lock=json.loads((R/'locked-candidate.json').read_text())['params'];conf=json.loads((R/'candidate-locked.json').read_text())
 rows=[]
 for r,slot,e,seed in itertools.product(ROLES,range(6),('armor','ward','burst'),range(48001,48009)):
    team=(r,'array','medic');gear=[kit(role,30,'damage',1) for role in team]
    old=roll_item(random.Random(address(seed,slot)),100+slot,30,slot=slot,quality=3)
    old=replace(old,effect=None)
    gear[0][slot]=old
    target=next((k for k in PREF[r] if k in AFFIXES[slot]),AFFIXES[slot][0])
    new=concentrate(old,target)
    if new is None:continue
    p=dict(lock,r4_mechanics=True,generic_effects=True,event_clock=True,conversion=conf['conversion'],special_channels=conf['special'],pressure=lock['pressure']*1.3)
    a=battle(team,e,seed,p,'adaptive',loadout=gear)
    gear[0][slot]=new;b=battle(team,e,seed,p,'adaptive',loadout=gear)
    pa=(1-a['enemy_hp'])*3600/(a['duration']+3);pb=(1-b['enemy_hp'])*3600/(b['duration']+3)
    rows.append(dict(role=r,slot=slot,enemy=e,seed=seed,target=target,progress_before=pa,progress_after=pb,progress_relative=pb/max(1,pa)-1,hp_delta=b['hp_time_mean']-a['hp_time_mean'],win_delta=b['win']-a['win']))
 csv_out('concentrate-raw.csv',rows)
 groups=collections.defaultdict(list)
 for x in rows:groups[(x['role'],x['slot'],x['enemy'],x['target'])].append(x)
 summary=[dict(role=k[0],slot=k[1],enemy=k[2],target=k[3],n=len(v),progress=avg(x['progress_relative'] for x in v),hp=avg(x['hp_delta'] for x in v),win=avg(x['win_delta'] for x in v)) for k,v in groups.items()]
 csv_out('concentrate-summary.csv',summary)
 print('pairs',len(rows),'useful cells',sum(x['progress']>=.03 or x['hp']>=.03 or x['win']>=.03 for x in summary),'total cells',len(summary),'overall mean',avg(x['progress_relative'] for x in rows))
if __name__=='__main__':run()

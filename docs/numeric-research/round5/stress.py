from core import *
from compare import LOCK
CONV=json.loads((R/'conversion-locked.json').read_text())
rows=[]
for team,e,lv,q,seed,arm in itertools.product([('sword','thunder','array'),('poison','summon','thunder'),('body','body','body'),('medic','medic','sword')],['armor','ward','burst','purge_flank'],[10,450],[0,1],range(40001,40009),['old','new','continuous_only']):
 gear=[kit(r,lv,'damage',q) for r in team]
 x=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,conversion=CONV if arm=='new' else {},cadence_continuous=arm=='continuous_only'),'adaptive',level=lv,anchor=lv,loadout=gear)
 rows.append(dict(team='+'.join(team),enemy=e,lv=lv,q=q,seed=seed,arm=arm,**x))
csv_out('stress-raw.csv',rows)
summary=[]
for k,g in itertools.groupby(sorted(rows,key=lambda x:(x['arm'],x['team'])),key=lambda x:(x['arm'],x['team'])):
 r=list(g);summary.append(dict(arm=k[0],team=k[1],n=len(r),win=avg([x['win'] for x in r]),progress=sum(1-x['enemy_hp'] for x in r)*3600/sum(x['duration']+3 for x in r),survival=avg([x['hp_time_mean'] for x in r]),max_events=max(x['max_events'] for x in r),max_procs=max(x['max_procs'] for x in r)))
csv_out('stress-summary.csv',summary);print(summary)

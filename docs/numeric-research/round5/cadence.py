from core import *
from compare import LOCK
rows=[]
for role,e,seed,cont,d in itertools.product(ROLES,('armor','burst','ward'),range(38001,38009),(False,True),(0,1,3,6)):
    team=(role,'array','medic')
    x=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,cadence_continuous=cont,rating_probe={'haste':d}),'adaptive',level=30,anchor=30)
    rows.append(dict(role=role,enemy=e,seed=seed,continuous=cont,delta=d,**x))
csv_out('cadence-raw.csv',rows)
summary=[]
for k,rs in itertools.groupby(sorted(rows,key=lambda r:(r['continuous'],r['delta'])),key=lambda r:(r['continuous'],r['delta'])):
    a=list(rs);summary.append(dict(continuous=k[0],delta=k[1],n=len(a),action_rate=sum(x['actions'] for x in a)/sum(x['duration'] for x in a),progress_rate=sum(1-x['enemy_hp'] for x in a)*3600/sum(x['duration']+3 for x in a),win=avg([x['win'] for x in a])))
csv_out('cadence-summary.csv',summary);print(summary)

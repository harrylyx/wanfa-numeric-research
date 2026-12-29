"""Equal +2 abstract rating budget probe; not actual slot legality, actual damage conversion and battle."""
from core import *
from compare import LOCK
KEYS=('attack','hp','armor','res','crit','haste','pen','shield','heal','dot','summon')
rows=[];base={}
for role,e,seed in itertools.product(ROLES,('armor','ward','burst','pack'),range(33001,33009)):
    team=(role,'array','medic')
    for key in KEYS:
        x=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,rating_probe={key:2.0}),'adaptive',pet='none')
        rows.append(dict(role=role,enemy=e,seed=seed,attribute=key,**x))
        if key=='attack':base[(role,e,seed)]=x
csv_out('attribute-battle-raw.csv',rows)
summary=[]
for k,rs in itertools.groupby(sorted(rows,key=lambda r:(r['attribute'],r['role'],r['enemy'])),key=lambda r:(r['attribute'],r['role'],r['enemy'])):
    rr=list(rs);bb=[base[(r['role'],r['enemy'],r['seed'])] for r in rr]
    def net(x):return sum(r['win'] for r in x)*3600/sum(r['duration']+B['rest'] for r in x)
    summary.append(dict(attribute=k[0],role=k[1],enemy=k[2],win_delta=avg([r['win']-b['win'] for r,b in zip(rr,bb)]),damage_delta=avg([r['damage']-b['damage'] for r,b in zip(rr,bb)]),hp_delta=avg([r['team_hp']-b['team_hp'] for r,b in zip(rr,bb)]),healed_delta=avg([r['healed']-b['healed'] for r,b in zip(rr,bb)]),net_delta=net(rr)-net(bb),net_relative=(net(rr)/net(bb)-1 if net(bb)>0 else None)))
csv_out('attribute-summary.csv',summary);print('rows',len(rows),'cells',len(summary))

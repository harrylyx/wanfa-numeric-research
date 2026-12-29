from core import *
from qd6 import fitgear,M,LOCK
C=json.loads((R/'micro-gates.json').read_text());CONF=json.loads((R/'candidate-locked.json').read_text())
TEMPLATES['plague']=[(480,28,18,25,1.9,'plague'),(180,10,12,14,2.5,'flank')]
rows=[]
for step in C['steps']:
 for f in (.98,1.,1.02):
    # Same actual candidate, small perturbation bounded; no fitting to prior holdout.
    c=dict(CONF['conversion']);s=dict(CONF['special'])
    if step=='conversion':
        for k in c:c[k]*=f
    else:
        for k in ('dot_point','summon_point','heal_point','flat_pen_point','crit_multiplier'):s[k]*=f
    rr=[]
    for t,e,seed,p,b,prof in itertools.product(C['teams'],C['enemies'],C['seeds'],C['pressure'],C['builds'],C['profiles']):
        gear=[fitgear(t[0],M[b[0]],prof,30),fitgear(t[1],M[b[1]],prof,30),kit(t[2],30,'damage',1)]
        x=battle(t,e,seed,dict(LOCK,event_clock=True,enemy_hazard=True,r4_mechanics=True,generic_effects=True,conversion=c,special_channels=s,pressure=LOCK['pressure']*p),'adaptive',loadout=gear,pet='turtle')
        rr.append(dict(step=step,factor=f,team='+'.join(t),enemy=e,seed=seed,pressure=p,build=b+'-'+prof,**x))
    rows+=rr;csv_out('micro-raw.csv',rows)
    print(step,f,'mean wins/h',sum(x['win'] for x in rr)*3600/sum(x['duration']+3 for x in rr),'winrate',avg(x['win'] for x in rr),flush=True)
if __name__=='__main__':pass

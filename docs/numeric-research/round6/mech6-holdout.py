from core import *
from qd6 import fitgear,M,LOCK
CONF=json.loads((R/'candidate-locked.json').read_text())
TEMPLATES['plague']=[(480,28,18,25,1.9,'plague'),(180,10,12,14,2.5,'flank')]
rows=[]
for k,r,e,p,seed in itertools.product('ABDEF',ROLES,('healer','purge_flank','plague'),(1.6,2.2),range(62001,62017)):
    team=(r,'array','medic') if seed%2 else (r,'poison','thunder')
    gear=fitgear(r,M[k],'trigger',30)
    control=[]
    for i in gear:
        if i.q>=3:
            f=1/(1-G['mechanic_reserve'][i.q]);i=replace(i,base=i.base*f,affix=tuple(replace(a,points=a.points*f) for a in i.affix),effect=None,setid=None)
            assert i.total()<=i.budget()+1e-7
        control.append(i)
    for arm,g in (('mechanism',gear),('scatter',control)):
        x=battle(team,e,seed,dict(LOCK,event_clock=True,enemy_hazard=True,r4_mechanics=True,generic_effects=True,conversion=CONF['conversion'],special_channels=CONF['special'],pressure=LOCK['pressure']*p),'adaptive',loadout=[g,*[kit(a,30,'damage',1) for a in team[1:]]],pet='turtle')
        rows.append(dict(mechanism=k,role=r,enemy=e,pressure=p,seed=seed,arm=arm,**x))
csv_out('mech6-holdout-raw.csv',rows)
summary=[]
for kk,rs in itertools.groupby(sorted(rows,key=lambda x:(x['mechanism'],x['role'],x['enemy'],x['pressure'])),key=lambda x:(x['mechanism'],x['role'],x['enemy'],x['pressure'])):
 z=list(rs);a=[r for r in z if r['arm']=='mechanism'];b=[r for r in z if r['arm']=='scatter']
 def perf(z):return sum(1-x['enemy_hp'] for x in z)*3600/sum(x['duration']+3 for x in z)
 summary.append(dict(mechanism=kk[0],role=kk[1],enemy=kk[2],pressure=kk[3],progress=perf(a)/max(1,perf(b))-1,win=avg(x['win'] for x in a)-avg(x['win'] for x in b),hp=avg(x['hp_time_mean'] for x in a)-avg(x['hp_time_mean'] for x in b)))
csv_out('mech6-holdout-summary.csv',summary)
for k in 'ABDEF':
 a=[x for x in summary if x['mechanism']==k]
 print(k,'gain',sum(x['progress']>=.05 or x['win']>=.05 for x in a),'loss',sum(x['progress']<=-.05 or x['win']<=-.05 for x in a),'max',max(x['progress'] for x in a))

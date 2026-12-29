from core import *
LOCK=json.loads((R/'locked-candidate.json').read_text())['params']
M=dict(zip('ABCDEFG',('echo','fracture','ember','mirror','hollow','lifeline','resonance')))
C=json.loads((R/'qd6-high-holdout-gates.json').read_text());CONF=json.loads((R/'dev6d.json').read_text())['candidate']
TEMPLATES['plague']=[(480,28,18,25,1.9,'plague'),(180,10,12,14,2.5,'flank')]
PROFILES={'offense':('attack','crit','pen','haste','dot','summon'),'defense':('hp','armor','res','shield','heal'),'sustain':('heal','hp','shield','res','haste'),'trigger':('haste','dot','summon','crit','shield','pen')}
def fitgear(role,m,profile,lv,form):
 g=kit(role,lv,'damage',1)
 for j in range(5):
    q=4 if j<4 else 3;i=kit(role,lv,'damage',q)[j]
    keys=sorted(AFFIXES[j],key=lambda k:PROFILES[profile].index(k) if k in PROFILES[profile] else 100)[:G['affix_counts'][q]]
    g[j]=replace(i,affix=tuple(Affix(k,3,i.affix[a].points) for a,k in enumerate(keys)),effect=m if q==3 else None,setid=m if q==4 else None)
    g[j].check()
    # Same nominal budget; unused mechanism reserve returned to original numerical allocation, not free addition.
    if (j<4 and (form=='legend' or form=='two' and j>=2)) or (j==4 and form!='legend'):
        qitem=g[j];f=1/(1-G['mechanic_reserve'][qitem.q])
        g[j]=replace(qitem,base=qitem.base*f,affix=tuple(replace(a,points=a.points*f) for a in qitem.affix),effect=None,setid=None)
        assert g[j].total()<=qitem.budget()+1e-7
 return g
def run():
 rows=[];summary=[]
 for cand in C['candidates']:
    config=CONF[cand];rr=[]
    for team,e,seed,p,(a,b),prof,form in itertools.product(C['teams'],C['enemy'],C['seed'],C['pressure'],itertools.permutations('ABDEF',2),C['profiles'],C['forms']):
        gear=[fitgear(team[0],M[a],prof,30,form),fitgear(team[1],M[b],prof,30,form),kit(team[2],30,'damage',1)]
        x=battle(team,e,seed,dict(LOCK,event_clock=True,enemy_hazard=True,r4_mechanics=True,generic_effects=True,conversion=config['conversion'],special_channels=config['special'],pressure=LOCK['pressure']*p),'adaptive',loadout=gear,pet='turtle')
        rr.append(dict(candidate=cand,team='+'.join(team),enemy=e,seed=seed,pressure=p,build=a+b+'-'+prof+'-'+form,**x))
    rows+=rr;csv_out('qd6-high-holdout-raw.csv',rows)
    builds=[];scores=collections.defaultdict(dict)
    for k,z in itertools.groupby(sorted(rr,key=lambda r:r['build']),key=lambda r:r['build']):
        xs=list(z);win=avg(r['win'] for r in xs);t=sum(r['duration']+3 for r in xs);net=sum(r['win'] for r in xs)*3600/t
        metrics=(avg(r['hp_time_mean'] for r in xs),sum(r['healed'] for r in xs)/t,sum(r['proc_count'] for r in xs)/t)
        cell=tuple(sum(x>=y for y in C[tag]) for x,tag in zip(metrics,('survival_bins','support_bins','proc_bins')))
        builds.append(dict(candidate=cand,build=k,win=win,net=net,cell=str(cell),survival=metrics[0],support=metrics[1],proc=metrics[2]))
        for ctx,inner in itertools.groupby(sorted(xs,key=lambda r:(r['team'],r['enemy'],r['pressure'])),key=lambda r:(r['team'],r['enemy'],r['pressure'])):
            a=list(inner);scores[k][ctx]=sum(r['win'] for r in a)*3600/sum(r['duration']+3 for r in a)
    summary+=builds;eligible=[x for x in builds if x['win']>=C['min_win']]
    cells={}
    for x in eligible:
        if x['cell'] not in cells or x['net']>cells[x['cell']]['net']:cells[x['cell']]=x
    tops=collections.Counter();ctx=list(next(iter(scores.values())))
    for c in ctx:
        v=max(scores[b][c] for b in scores);best=[b for b in scores if abs(scores[b][c]-v)<1e-8]
        for b in best:tops[b]+=1/len(best)
    shares=[x/len(ctx) for x in tops.values()]
    print(cand,'eligible',len(eligible),'coverage',len(cells),'topshare',max(shares),'mean',avg(x['net'] for x in builds),'best',max(x['net'] for x in builds),'effective',math.exp(-sum(p*math.log(p) for p in shares)),flush=True)
    csv_out('qd6-high-holdout-builds.csv',summary)
if __name__=='__main__':run()

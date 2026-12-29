from core import *
from compare import load,LOCK
CONF=json.loads((R/'event-mechanics.json').read_text())
# generic leave-out untouched baseline + independent paired seeds, 7 effects across all 7 classes.
def run():
    rows=[]
    for effect,role,e,seed in itertools.product(CONF['mechanics'],ROLES,['pack','armor','ward','purge_flank','burst'],range(24001,24009)):
        # Include two independent ally contexts: random roles selected by stable seed; known trigger ally half of sample.
        support=({'ember':'poison','resonance':'sword','mirror':'body','lifeline':'array','hollow':'summon'}.get(effect,'thunder'))
        other='medic' if seed%2 else 'array'
        team=(role,support,other)
        for condition in ('mechanic','scatter'):
            x=load(role,'full' if condition=='mechanic' else 'full_scatter')
            if condition=='mechanic':
                x=[replace(i,effect=effect if i.effect else None,setid=effect if i.setid else None) for i in x]
            gear=[x,*[kit(r,30,'damage',1) for r in team[1:]]]
            pet='turtle' if seed%2 else 'bird'
            b=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True),'adaptive',loadout=gear,pet=pet)
            rows.append(dict(effect=effect,role=role,enemy=e,seed=seed,team='+'.join(team),pet=pet,condition=condition,**b))
    csv_out('event-pairs.csv',rows)
    summary=[]
    for k,rs in itertools.groupby(sorted(rows,key=lambda r:(r['effect'],r['role'],r['enemy'])),key=lambda r:(r['effect'],r['role'],r['enemy'])):
        rr=list(rs);x=[r for r in rr if r['condition']=='mechanic'];y=[r for r in rr if r['condition']=='scatter']
        def net(a):return sum(r['win'] for r in a)*3600/sum(r['duration']+B['rest'] for r in a)
        summary.append(dict(effect=k[0],role=k[1],enemy=k[2],win_delta=avg([r['win'] for r in x])-avg([r['win'] for r in y]),net_effect=net(x),net_scatter=net(y),net_delta=(net(x)/net(y)-1 if net(y) else None),damage_delta=avg([a['damage']-b['damage'] for a,b in zip(x,y)]),hp_delta=avg([a['team_hp']-b['team_hp'] for a,b in zip(x,y)]),proc_delta=avg([a['proc_count']-b['proc_count'] for a,b in zip(x,y)]),max_events=max(r['max_events'] for r in rr),max_procs=max(r['max_procs'] for r in rr)))
    csv_out('event-summary.csv',summary)
    print('paired fight rows',len(rows),'summary',len(summary))
if __name__=='__main__':run()

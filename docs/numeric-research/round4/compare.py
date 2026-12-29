from core import *
GATE=json.loads((R/'gates.json').read_text())
LOCK=json.loads((R/'locked-candidate.json').read_text())['params']
# Same intrinsic total budget. The scatter puts reserved mechanism points back into original affixes.
def load(role,mode):
    gear=kit(role,30,'damage',1)
    if mode=='common':return kit(role,30,'damage',0)
    if mode in ('legend','legend_scatter'):
        gear[0]=kit(role,30,'damage',3)[0]
    elif mode in ('set2','set2_scatter','set4','set4_scatter','full','full_scatter'):
        n=2 if mode.startswith('set2') else 4
        for s in range(n):gear[s]=kit(role,30,'damage',4)[s]
        if mode.startswith('full'):gear[4]=kit(role,30,'damage',3)[4]
    if mode.endswith('scatter'):
        for s,i in enumerate(gear):
            if i.q<3:continue
            # comparator same exact nominal budget, using full stat budget. Test-only suppressing mechanism allocation.
            f=1/(1-G['mechanic_reserve'][i.q]);gear[s]=replace(i,base=i.base*f,affix=tuple(replace(a,points=a.points*f) for a in i.affix),effect=None,setid=None)
            assert gear[s].total()<=i.budget()+1e-8
    return gear
def run():
    rows=[]
    for partition in ('dev','holdout'):
        enemies=GATE[partition+'_enemy'];seeds=GATE['seeds'][partition]
        for role,e,seed,style,pattern in itertools.product(ROLES,enemies,seeds,['adaptive','damage'],['legend','set2','set4','full']):
            other=['array','thunder'] if partition=='dev' else ['medic','summon']
            if role in other:other=['body','poison'] if partition=='dev' else ['sword','array']
            team=[role,*other]
            pet={'thunder':'bird','poison':'fire','medic':'wood','body':'turtle','sword':'fox'}.get(role,'none')
            for mode in (pattern,pattern+'_scatter'):
                gear=[load(role,mode),kit(other[0],30,'damage',1),kit(other[1],30,'damage',1)]
                res=battle(team,e,seed,dict(LOCK,r4_mechanics=True),style,loadout=gear,pet=pet)
                rows.append(dict(partition=partition,role=role,enemy=e,seed=seed,style=style,pattern=pattern,mode=mode,pet=pet,team='+'.join(team),**res))
        csv_out('battle-pairs.csv',rows)
    summary=[]
    for k,rs_iter in itertools.groupby(sorted(rows,key=lambda x:(x['partition'],x['role'],x['enemy'],x['style'],x['pattern'])),key=lambda x:(x['partition'],x['role'],x['enemy'],x['style'],x['pattern'])):
        rs=list(rs_iter);pair={}
        for r in rs:pair.setdefault(r['seed'],{})[r['mode'].endswith('scatter')]=r
        a=[v[False] for v in pair.values()];b=[v[True] for v in pair.values()]
        def net(x):return sum(r['win'] for r in x)/(sum(r['duration']+B['rest'] for r in x)/3600)
        summary.append(dict(zip(('partition','role','enemy','style','pattern'),k))|{'n':len(a),'win_effect':avg([x['win'] for x in a]),'win_scatter':avg([x['win'] for x in b]),'win_delta':avg([x['win'] for x in a])-avg([x['win'] for x in b]),'win_per_h_effect':net(a),'win_per_h_scatter':net(b),'relative_net_gain':(net(a)/net(b)-1) if net(b)>0 else None,'damage_delta':avg([x['damage']-y['damage'] for x,y in zip(a,b)]),'remaining_hp_delta':avg([x['team_hp']-y['team_hp'] for x,y in zip(a,b)]),'proc_delta':avg([x['proc_count']-y['proc_count'] for x,y in zip(a,b)]),'max_events':max(x['max_events'] for x in a+b),'max_procs':max(x['max_procs'] for x in a+b)})
    csv_out('battle-summary.csv',summary)
    ordinary=[]
    for role,e,seed in itertools.product(ROLES,TEMPLATES,GATE['seeds']['holdout'][:8]):
        team=(role,'sword','array')
        x=battle(team,e,seed,dict(P['ordinary'],r4_mechanics=True),'adaptive',loadout=[load(r,'common') for r in team])
        ordinary.append(dict(role=role,enemy=e,seed=seed,**x))
    csv_out('ordinary-common.csv',ordinary)
    print('rows',len(rows),'summary',len(summary),'ordinary',len(ordinary),'wins',avg([x['win'] for x in ordinary]),flush=True)
if __name__=='__main__':run()

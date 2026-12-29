"""Actual no-repeat 4-piece school collection with separate target pity; school-specific set mechanics test only."""
from core import *
HARD_SET=260
def set_journey(seed,lv,stress):
    rng=random.Random(seed);role='sword';owned=set();counter={};pulls=0;guaranteed=0
    while len(owned)<4:
        slot=next(i for i in range(6) if i not in owned);n=counter.get(slot,0);forced=n==HARD_SET-1
        pulls+=1
        if forced:
            item=replace(roll_item(rng,pulls,lv,slot,role,quality=4,depth_bonus=True,stress=stress),setid=role);guaranteed+=1
        else:item=roll_item(rng,pulls,lv,slot if rng.random()<.45 else None,role,stress=stress,depth_bonus=True)
        if item.setid==role:
            owned.add(item.slot)
            if item.slot==slot:counter[slot]=0
            else:counter[slot]=n+1
        else:counter[slot]=n+1
        assert counter[slot]<HARD_SET or slot in owned
        assert pulls<=4*HARD_SET
    return pulls,guaranteed
rows=[]
for level,stress in itertools.product([1,150,450],[False,True]):
    x=[set_journey(seed,level,stress) for seed in range(21001,22001)]
    pulls=[a[0] for a in x]
    rows.append({'level':level,'stress':stress,'samples':len(x),'mean_drops':avg(pulls),'p50_drops':quant(pulls,.5),'p90_drops':quant(pulls,.9),'max_drops':max(pulls),'p90_hours_at_50_items_h':quant(pulls,.9)/50,'hard_max_drops':4*HARD_SET,'mean_guarantees':avg([a[1] for a in x])})
csv_out('set-target-collection.csv',rows)
# same 4 mythic items, identical base/affix ratings; only 4-piece match changes vs scattered set ids.
p=json.loads((R/'locked-candidate.json').read_text())['params'];p={**p,'school_set_mechanics':True}
pair=[]
for role,enemy,seed in itertools.product(ROLES,TEMPLATES,range(22201,22217)):
    rest=[r for r in ('sword','body','medic','thunder') if r!=role][:2];team=[role,*rest]
    gear=[kit(role,30,'damage',q=4 if idx==0 else 1) for idx,role in enumerate(team)]
    # role-matched 4 pieces, remaining 2 scattered: test occupying slots and matching compared to equal ordinary budgets.
    matching=[[replace(i,setid=team[0] if i.slot<4 else ROLES[(ROLES.index(team[0])+1)%7]) for i in gear[0]],*gear[1:]]
    scattered=[[replace(i,setid=ROLES[(ROLES.index(team[0])+i.slot+1)%7]) for i in gear[0]],*gear[1:]]
    a=battle(team,enemy,seed,p,'adaptive',loadout=scattered)
    b=battle(team,enemy,seed,p,'adaptive',loadout=matching)
    pair.append({'role':role,'enemy':enemy,'seed':seed,'scatter_win':a['win'],'match_win':b['win'],'scatter_duration':a['duration'],'match_duration':b['duration'],'scatter_enemy_hp':a['enemy_hp'],'match_enemy_hp':b['enemy_hp']})
csv_out('school-set-pairs.csv',pair)
summary=[]
for role in ROLES:
    rs=[r for r in pair if r['role']==role]
    summary.append({'role':role,'n':len(rs),'scatter_win':avg([r['scatter_win'] for r in rs]),'match_win':avg([r['match_win'] for r in rs]),'win_delta':avg([r['match_win']-r['scatter_win'] for r in rs]),'enemy_hp_delta':avg([r['match_enemy_hp']-r['scatter_enemy_hp'] for r in rs]),'paired_wins_both':sum(r['scatter_win']==r['match_win']==1 for r in rs),'paired_time_delta_mean_both_win':avg([r['match_duration']-r['scatter_duration'] for r in rs if r['match_win']==r['scatter_win']==1])})
csv_out('school-set-summary.csv',summary)
print(json.dumps({'collection':rows,'set_pairs':len(pair),'by_role':summary},indent=2))

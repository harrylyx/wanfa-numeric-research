"""Development-only multiobjective grid; held-out evaluated only after config locked."""
from core import *
import sys
GATE=json.loads((R/'gates.json').read_text());DEV=[tuple(x) for x in GATE['calibration_dev_teams']];ENEMY=GATE['base_enemy_types']
STYLES=('damage','adaptive','defense_guard');DEV_SEEDS=range(9101,9107);TEST_SEEDS=range(9901,9917)
def support(t):return 'body' in t or 'medic' in t
def matrix(teams,enemies,seed_range,params,styles=STYLES,gear_quality=1):
    raw=[];cells=[]
    for team,enemy,style in itertools.product(teams,enemies,styles):
        results=[]
        for seed in seed_range:
            kw={} if gear_quality==1 else {'loadout':[kit(role,30,'defense' if style=='defense_guard' else 'damage',gear_quality) for role in team]}
            v=battle(team,enemy,seed,params,style,**kw);results.append(v)
            raw.append({'team':'+'.join(team),'enemy':enemy,'policy':style,'seed':seed,**v})
        cells.append({'team':'+'.join(team),'support':support(team),'enemy':enemy,'policy':style,'win':avg([r['win'] for r in results]),'duration':quant([r['duration'] for r in results if r['win']],.5),'duration_all':quant([r['duration'] for r in results],.5),'enemy_hp':avg([r['enemy_hp'] for r in results]),'guard_actions':avg([r['guard_actions'] for r in results])})
    return raw,cells
def metrics(raw,cells):
    win=avg([r['win'] for r in raw]);inter=avg([.1<=c['win']<=.9 for c in cells])
    damage_cells=[c for c in cells if c['policy']=='damage']
    by_team=collections.defaultdict(list)
    by_enemy=collections.defaultdict(list)
    for c in cells:by_team[(c['team'],c['policy'])].append(c);by_enemy[c['enemy']].append(c)
    viable_no=viable_yes=0
    for key,group in by_team.items():
        count=sum(c['win']>=.6 for c in group)
        if group[0]['support']:viable_yes=max(viable_yes,count)
        else:viable_no=max(viable_no,count)
    # Each opponent is compared by win rate, then conditional median duration. Best policy/team identity should differ.
    winners={}
    for enemy,group in by_enemy.items():
        best=max(group,key=lambda c:(c['win'],-(c['duration'] or 9999)))
        winners[enemy]=(best['team'],best['policy'])
    damage_universal=False
    for (team,style),group in by_team.items():
        if style=='damage' and all(c['win']>.95 for c in group):damage_universal=True
    # require distinct choices and paired advantage that isn't mere deterministic tie: report largest win delta or >10% time savings
    choice_advantages=0
    for enemy,group in by_enemy.items():
        by=collections.defaultdict(dict)
        for c in group:by[c['team']][c['policy']]=c
        if any(v['adaptive']['win']-v['damage']['win']>=.10 or v['defense_guard']['win']-v['damage']['win']>=.10 for v in by.values()):choice_advantages+=1
    ordinary_p50=quant([r['duration'] for r in raw if r['win']],.5)
    return {'mean_win':win,'middle_fraction':inter,'best_no_support_enemy_count':viable_no,'best_support_enemy_count':viable_yes,'distinct_enemy_winners':len(set(winners.values())),'mechanisms_guard_advantage':choice_advantages,'damage_universal':damage_universal,'win_duration_p50':ordinary_p50,'max_events':max(r['max_events'] for r in raw),'max_procs':max(r['max_procs'] for r in raw)}
def losses(m):
    # Predeclared objective deficits (no weights to force tradeoff). Pareto then choose min total normalized deficit.
    lo=max(0,.40-m['mean_win'])+max(0,m['mean_win']-.85)
    mid=max(0,.20-m['middle_fraction'])
    no=max(0,3-m['best_no_support_enemy_count'])/3
    yes=max(0,3-m['best_support_enemy_count'])/3
    distinct=max(0,2-m['distinct_enemy_winners'])/2
    guard=max(0,2-m['mechanisms_guard_advantage'])/2
    universal=int(m['damage_universal'])
    return (lo,mid,no,yes,distinct,guard,universal)
def dominates(a,b):return all(x<=y+1e-12 for x,y in zip(a,b)) and any(x<y-1e-12 for x,y in zip(a,b))
def main():
    ordinary_raw,ordinary_cells=matrix(DEV,ENEMY,DEV_SEEDS,P['ordinary'])
    om=metrics(ordinary_raw,ordinary_cells)
    csv_out('dev-ordinary.csv',ordinary_cells)
    grid=P['challenge_grid'];rows=[];candidates=[]
    for idx,values in enumerate(itertools.product(*grid.values())):
        params=dict(zip(grid.keys(),values));raw,cells=matrix(DEV,ENEMY,DEV_SEEDS,params);m=metrics(raw,cells);l=losses(m)
        rows.append({'candidate':idx,**params,**m,**{f'loss_{i}':v for i,v in enumerate(l)},'loss_total':sum(l)})
        candidates.append((idx,params,m,l))
    front=[x for x in candidates if not any(dominates(y[3],x[3]) for y in candidates if y[0]!=x[0])]
    # tie-break fixed: min sum of gate deficits then distance to challenge mean 0.65 then configured candidate ID.
    winner=min(front,key=lambda x:(sum(x[3]),abs(x[2]['mean_win']-.65),x[0]))
    csv_out('development-grid.csv',rows)
    csv_out('development-pareto.csv',[rows[x[0]] for x in front])
    lock={'candidate':winner[0],'params':winner[1],'development':winner[2],'development_losses':winner[3],'ordinary_dev':om,'dev_battles':len(rows)*len(DEV)*len(ENEMY)*len(STYLES)*len(DEV_SEEDS),'pareto_size':len(front),'gates_sha256':hashlib.sha256((R/'gates.json').read_bytes()).hexdigest(),'parameters_sha256':hashlib.sha256((R/'parameters.json').read_bytes()).hexdigest()}
    (R/'locked-candidate.json').write_text(json.dumps(lock,indent=2))
    print(json.dumps(lock,indent=2),flush=True)
    # Unseen distinct combinations and unfamiliar mechanism, independent new seeds. Do not change lock after.
    held=[t for t in itertools.combinations(ROLES,3) if tuple(sorted(t)) not in {tuple(sorted(d)) for d in DEV}]
    enemies=ENEMY+[GATE['held_out_enemy_type']]
    cr,cc=matrix(held,enemies,TEST_SEEDS,winner[1])
    oraw,oc=matrix(held,enemies,TEST_SEEDS,P['ordinary'])
    csv_out('heldout-challenge-raw.csv',cr);csv_out('heldout-challenge-cells.csv',cc)
    csv_out('heldout-ordinary-raw.csv',oraw);csv_out('heldout-ordinary-cells.csv',oc)
    cmet=metrics(cr,cc);omet=metrics(oraw,oc)
    # repeated-school and alternative positions aren't in development.
    alt=[('sword','sword','array'),('medic','medic','body'),('thunder','thunder','summon'),('body','body','body'),('array','sword','body'),('summon','poison','medic')]
    # common q0 kit: low-quality can still work at ordinary level. no gacha required.
    ar,ac=matrix(alt,enemies,range(10001,10009),winner[1]);qr,qc=matrix(alt,enemies,range(10001,10009),P['ordinary'],gear_quality=0)
    csv_out('holdout-positions-repeat.csv',ac);csv_out('holdout-low-quality.csv',qc)
    # support/position comparison and pet effects on same seeds; report rather than tuning.
    petrows=[]
    for team,enemy,pet in itertools.product(alt[:3],enemies,PET):
        results=[battle(team,enemy,s,winner[1],'adaptive',pet=pet) for s in range(10021,10029)]
        petrows.append({'team':'+'.join(team),'enemy':enemy,'pet':pet,'win':avg([x['win'] for x in results]),'time_p50':quant([x['duration'] for x in results if x['win']],.5),'pet_damage':avg([x['pet_damage'] for x in results]),'pet_healing':avg([x['pet_healing'] for x in results])})
    csv_out('pet-effects.csv',petrows)
    out={'challenge':cmet,'challenge_losses':losses(cmet),'ordinary':omet,'ordinary_pass':omet['mean_win']>=.85 and 10<=omet['win_duration_p50']<=35,'challenge_battles':len(cr),'ordinary_battles':len(oraw),'repeated_battles':len(ar),'low_quality_battles':len(qr),'low_quality_mean_win':avg([x['win'] for x in qr]),'unseen_enemy_mean_win':avg([r['win'] for r in cr if r['enemy']==GATE['held_out_enemy_type']]),'locked':lock}
    (R/'heldout-results.json').write_text(json.dumps(out,indent=2))
    print(json.dumps(out,indent=2),flush=True)
if __name__=='__main__':main()

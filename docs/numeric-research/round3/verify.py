"""Locked-model replay, paired gear substitutions, extreme-level and state/ledger invariants."""
from core import *
import economy
LOCK=json.loads((R/'locked-candidate.json').read_text())
dev={tuple(sorted(x)) for x in json.loads((R/'gates.json').read_text())['calibration_dev_teams']}
held=[t for t in itertools.combinations(ROLES,3) if tuple(sorted(t)) not in dev]
params=LOCK['params']
# Reproduce a pre-existing raw held-out sample after economic-only parameter/gear-generator extensions.
raw=list(csv.DictReader((R/'heldout-challenge-raw.csv').open()))
for x in raw[::521]:
    actual=battle(tuple(x['team'].split('+')),x['enemy'],int(x['seed']),params,x['policy'])
    assert int(x['win'])==actual['win'] and float(x['duration'])==actual['duration'] and x['failure']==actual['failure']
# All stable same-level calculations up to 1e9; no arbitrary cap. Huge differential intentionally rejects for log-domain implementation.
level_rows=[]
for lv in [1,30,1000,1000000,1000000000]:
    a=battle(('sword','thunder','summon'),'burst',42,params,'adaptive',level=lv,anchor=lv)
    b=battle(('sword','thunder','summon'),'burst',42,params,'adaptive',level=30,anchor=30)
    assert a==b
    assert math.isfinite(logscale(lv))
    level_rows.append({'floor':lv,'log10_scale':logscale(lv)/math.log(10),'relative_same':rel(lv,lv),'relative_gear_minus_one':rel(max(1,lv-1),lv),**a})
csv_out('extreme-scale.csv',level_rows)
extreme_rejected=False
try:rel(1,1000000000)
except ValueError:extreme_rejected=True
assert extreme_rejected
# Paired controlled policy/gear; 31 held teams × 7 scenarios × 8 new seeds.
pairs=[]
for team,enemy,seed in itertools.product(held,TEMPLATES,range(18001,18009)):
    rows={}
    for strat in ('damage','adaptive','defense_guard'):
        rows[strat]=battle(team,enemy,seed,params,strat)
    base=rows['damage'];a=rows['adaptive'];d=rows['defense_guard']
    pairs.append({'team':'+'.join(team),'enemy':enemy,'seed':seed,'damage_win':base['win'],'adaptive_win':a['win'],'defense_win':d['win'],'damage_time':base['duration'],'adaptive_time':a['duration'],'defense_time':d['duration'],'adaptive_guard_actions':a['guard_actions'],'defense_guard_actions':d['guard_actions']})
csv_out('paired-policy-gear.csv',pairs)
# Same actual rare item substitution; compare regular vs high quality on one role/slot. Actual random q0 kit and one q3 target.
rare=[]
for team,enemy,seed in itertools.product(held[:10],TEMPLATES,range(18101,18109)):
    rng=random.Random(address(seed,*team,enemy));items=[[roll_item(rng,i*6+j,30,slot=j,quality=0) for j in range(6)] for i in range(3)]
    before=battle(team,enemy,seed,params,'adaptive',loadout=items)
    new=[list(g) for g in items];new[0][0]=replace(roll_item(rng,99,30,slot=0,quality=3),effect=team[0])
    after=battle(team,enemy,seed,params,'adaptive',loadout=new)
    rare.append({'team':'+'.join(team),'enemy':enemy,'seed':seed,'win_before':before['win'],'win_after':after['win'],'enemy_hp_before':before['enemy_hp'],'enemy_hp_after':after['enemy_hp'],'duration_before':before['duration'],'duration_after':after['duration']})
csv_out('ordinary-to-legendary-pairs.csv',rare)
# Two exact seeded 1-hour checks of current candidate (no need to repeat entire 90d).
economy.FLOW=True;economy.DEPTH=True;E.update(economy.FLOW_CFG['overrides'])
def one():
    a=economy.Journey(19001,'active')
    for _ in range(4):a.farm(900,exact=True)
    a.check()
    return {'snapshot':a.snapshot(3600),'items':sorted((uid,economy.logitem(i)) for uid,i in a.bag.items()),'gear':[[economy.logitem(i) for i in g] for g in a.gear],'focus':{str(k):asdict(f) for k,f in a.focus_states.items()},'balance':dict(a.ledger.bal)}
p1,p2=one(),one();assert p1==p2
out={'locked_replay_samples':len(raw[::521]),'same_level_extreme_cases':len(level_rows),'far_gap_explicitly_rejected_not_passed':extreme_rejected,'policy_pairs':len(pairs),
     'adaptive_win_delta':avg([r['adaptive_win']-r['damage_win'] for r in pairs]),'adaptive_win_gain_count':sum(r['adaptive_win']>r['damage_win'] for r in pairs),'adaptive_win_loss_count':sum(r['adaptive_win']<r['damage_win'] for r in pairs),
     'defense_vs_adaptive_delta':avg([r['defense_win']-r['adaptive_win'] for r in pairs]),'defense_vs_adaptive_gain_count':sum(r['defense_win']>r['adaptive_win'] for r in pairs),'defense_vs_adaptive_loss_count':sum(r['defense_win']<r['adaptive_win'] for r in pairs),
     'legendary_pairs':len(rare),'legendary_win_delta':avg([r['win_after']-r['win_before'] for r in rare]),'legendary_enemy_hp_delta':avg([r['enemy_hp_after']-r['enemy_hp_before'] for r in rare]),
     'deterministic_1h_equal':True,'hash':p1['snapshot']['ledger_hash']}
(R/'verify-results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))

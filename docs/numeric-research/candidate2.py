"""Research-only: base survival/defense budget tradeoff + separately calibrated enemy HP/ATK."""
from research import *
# Hypothesis: choose independent attack factor rather than multiply HP/ATK/RES all together.
# Calibrate HP to a stated *duration* target with essentially no incoming damage, then tune attack pressure on dev only.
dev=[('sword','body','medic'),('thunder','poison','array'),('summon','array','body'),('sword','thunder','summon')]
dev_keys={tuple(sorted(t)) for t in dev}
held=[t for t in itertools.combinations(CLASSES,3) if tuple(sorted(t)) not in dev_keys]
# Target selection declared before running. No fitting to held-out. No per-team enemy changes.
target_duration=20.0
hp_rows=[];hp_scales={}
for kind in ENEMIES:
    candidates=[]
    for h in [1.5,2.0,2.5,3.0,3.5,4.0]:
        rs=[battle(team,kind,seed,enemy_hp=h,enemy_atk=.35,enemy_res=1.0,survival_floor=130) for team in dev for seed in range(8101,8107)]
        duration=statistics.median(r['duration'] for r in rs);wins=statistics.mean(r['win'] for r in rs)
        hp_rows.append({'enemy':kind,'hp_scale':h,'duration_p50':duration,'win_rate':wins})
        candidates.append((abs(duration-target_duration)+10*(1-wins),h))
    hp_scales[kind]=min(candidates)[1]
write_csv('candidate2-hp-fit.csv',hp_rows)
# One common enemy attack factor (same across all classes). Choose minimum loss relative to farm/challenge target
# and excessive support-vs-offense gap; support isn't forbidden to have better survival.
attackrows=[]
for atk in [.75,1.0,1.25,1.5,1.75,2.0]:
    sets={False:[],True:[]}
    for team,kind,seed in itertools.product(dev,ENEMIES,range(8201,8209)):
        support=('body' in team or 'medic' in team)
        r=battle(team,kind,seed,enemy_hp=hp_scales[kind],enemy_atk=atk,enemy_res=1.0,survival_floor=130,guard_policy=True,build='defense' if not support else 'build')
        sets[support].append(r['win'])
    no,yes=map(statistics.mean,(sets[False],sets[True]))
    # candidate target moderately challenging. Penalize zero viability and excessive gap, also all wins.
    objective=abs(no-.65)+abs(yes-.8)+2*max(0,yes-no-.25)+2*max(0,.45-no)
    attackrows.append({'attack_scale':atk,'dev_no_support':no,'dev_support':yes,'loss':objective})
attack_scale=min(attackrows,key=lambda r:r['loss'])['attack_scale'];write_csv('candidate2-atk-fit.csv',attackrows)
# Disjoint held-out teams (31) and seeds and hostile variants, no fit after observing.
rows=[]
for team,kind,seed,policy,variant in itertools.product(held,ENEMIES,range(8301,8317),['damage','defense','defense_guard'],['none','flank','cleanse','heal_cut']):
    support=('body' in team or 'medic' in team)
    r=battle(team,kind,seed,enemy_hp=hp_scales[kind],enemy_atk=attack_scale,enemy_res=1.,survival_floor=130,guard_policy=policy=='defense_guard',build='build' if policy=='damage' else 'defense',variant=variant)
    rows.append({'team':'+'.join(team),'support':support,'enemy':kind,'seed':seed,'policy':policy,'variant':variant,**r})
write_csv('candidate2-heldout-raw.csv',rows)
summary=[]
for p,v,support in itertools.product(['damage','defense','defense_guard'],['none','flank','cleanse','heal_cut'],[False,True]):
    rs=[r for r in rows if r['policy']==p and r['variant']==v and r['support']==support]
    summary.append({'policy':p,'variant':v,'support':support,'n':len(rs),'wins':statistics.mean(r['win'] for r in rs),'duration_p50':quantile([r['duration'] for r in rs],.5),'win_duration_p50':quantile([r['duration'] for r in rs if r['win']],.5) if any(r['win'] for r in rs) else -1})
write_csv('candidate2-summary.csv',summary)
# Revenue-to-operation calibration using observed normalized macro current balances, not inventing sinks.
# denominator = real candidate forge costs at observed proxy floor. Ratios are pre-spend balance affordances.
cost_rows=[]
with (ROOT/'economy-summary.csv').open() as f:
    for row in csv.DictReader(f):
        if row['policy']!='craft_enhance':continue
        floor=int(row['floor_proxy_p50']);scale=(1+floor/100)**E['normalized_cost_exponent']
        sc=round(E['normalized_craft_stone']*scale);ic=round(E['normalized_craft_iron']*scale)
        stone=int(row['stone_p50']);iron=int(row['iron_p50'])
        cost_rows.append({'sessions_day':row['sessions_day'],'hours':row['calendar_hours'],'floor_proxy':floor,'stone':stone,'iron':iron,
            'craft_stone_cost':sc,'craft_iron_cost':ic,'available_stone_operations':stone/sc,'available_iron_operations':iron/ic,
            'actual_affordable_operations':min(stone//sc,iron//ic),'excess_iron_in_craft_equiv':max(0,iron/ic-stone/sc)})
write_csv('economy-affordability.csv',cost_rows)
print(json.dumps({'hp_calibration':hp_scales,'atk_calibration':attack_scale,'held_out_teams':len(held),'battles':len(rows),'summary':summary},indent=2))

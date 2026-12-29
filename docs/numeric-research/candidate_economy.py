"""Derive drop ratio from real operation prices, compare sources; not production tuning."""
from research import *
# At farming equilibrium, average each item can be salvaged weighted by quality.
# No new consumptive system. Target ratio iron income : stone income = iron craft cost : stone cost.
salvage_per_drop=sum(w*v for w,v in zip(G['quality_weights'],G['salvage_iron']))
salvage_fraction=.95 # hypothesis: mature farm bag 95% not equipped, check real source ledger later
sample=[]
for floor in [30,100,300]:
    scale=(1+floor/100)**E['normalized_reward_exponent']
    target_iron_per_win=E['stone_per_win']*scale*(E['normalized_craft_iron']/E['normalized_craft_stone'])
    iron_from_salvage=G['drop_probability']*salvage_fraction*salvage_per_drop
    direct=max(0.,(target_iron_per_win-iron_from_salvage)/scale)
    sample.append({'floor':floor,'scale':scale,'stone_per_win':E['stone_per_win']*scale,'target_total_iron_per_win':target_iron_per_win,
        'salvage_iron_per_win':iron_from_salvage,'direct_iron_base_candidate':direct})
write_csv('economy-source-fit.csv',sample)
# median across 3 reference depths is fixed before rerun.
E['iron_per_win']=round(statistics.median(r['direct_iron_base_candidate'] for r in sample),2)
print('direct_iron_base',E['iron_per_win'])
init_lookup();economy_surrogate('-source-fit')
def analyze(file,label):
    rows=[]
    with (ROOT/file).open() as f:
        data=list(csv.DictReader(f))
    for sessions,hours in itertools.product([1,2,3],[1,8,24,168,720]):
        cohort=[r for r in data if int(r['sessions_day'])==sessions and int(r['calendar_hours'])==hours and r['policy']=='craft_enhance']
        stone=[];iron=[];actual=[]
        for r in cohort:
            floor=int(r['floor_proxy']);scale=(1+floor/100)**E['normalized_cost_exponent']
            stc=round(E['normalized_craft_stone']*scale);irc=round(E['normalized_craft_iron']*scale)
            a=int(r['stone'])/stc;b=int(r['iron'])/irc
            stone.append(a);iron.append(b);actual.append(min(a,b))
        rows.append({'variant':label,'sessions_day':sessions,'calendar_hours':hours,'stone_ops_p50':quantile(stone,.5),'iron_ops_p50':quantile(iron,.5),
                     'both_ops_p10':quantile(actual,.1),'both_ops_p50':quantile(actual,.5),'both_ops_p90':quantile(actual,.9),'less_than_one_op_fraction':statistics.mean(x<1 for x in actual)})
    return rows
write_csv('economy-source-fit-affordability.csv',analyze('economy-cohorts.csv','base_2iron')+analyze('economy-cohorts-source-fit.csv','refit_iron'))

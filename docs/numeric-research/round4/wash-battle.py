from core import *
from wash import operation,HARD,MIN_TIER
from compare import LOCK
rows=[]
for role,e,seed in itertools.product(ROLES,('pack','armor','ward','burst','purge_flank'),range(31001,31017)):
    team=(role,'medic','array');gear=[kit(r,30,'damage',1) for r in team]
    old=gear[0][0];idx=0;target=old.affix[idx].key;new=old
    for a in range(1,HARD+1):
        new,success,_=operation(new,role,idx,target,a,seed)
        if success:break
    def fight(item):
        return battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True),'adaptive',loadout=[[item,*gear[0][1:]],*gear[1:]],pet='turtle')
    pre,post=fight(old),fight(new)
    # same 90 stone/45 essence baseline scaled to Lv=30, actual gross cost each purchased attempt.
    price=(1+.3)**E['cost_exponent'];stone=math.ceil(90*price)*a;ess=math.ceil(45*price)*a
    rows.append(dict(role=role,enemy=e,seed=seed,attempts=a,stone=stone,essence=ess,score_delta=item_score(role,new,30)/item_score(role,old,30)-1,win_before=pre['win'],win_after=post['win'],time_before=pre['duration'],time_after=post['duration'],damage_delta=post['damage']-pre['damage'],hp_delta=post['team_hp']-pre['team_hp']))
csv_out('wash-battle-pairs.csv',rows)
print('pairs',len(rows),'wins difference',avg([r['win_after']-r['win_before'] for r in rows]),'mean slot gain',avg([r['score_delta'] for r in rows]),'time both win',avg([r['time_after']-r['time_before'] for r in rows if r['win_before'] and r['win_after']]),'attempts P50/P90',quant([r['attempts'] for r in rows],.5),quant([r['attempts'] for r in rows],.9))

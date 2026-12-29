"""Explicit weapon/role goal + per-target hard pity. Research-only independent generator."""
from core import *
HARD=160
POOL=('sword','thunder','body','summon','medic')
TARGET={'sword':'sword','thunder':'thunder','body':'body','summon':'summon','medic':'medic','poison':'sword','array':'thunder'}
@dataclass
class Focus:
    school:str;slot:int;miss:int=0;acquired:int=0
def focused_drop(rng,uid,lv,focus,boss=False,stress=False,depth_bonus=False):
    assert 0<=focus.miss<HARD
    forced=focus.miss==HARD-1
    if forced:
        item=roll_item(rng,uid,lv,focus.slot,focus.school,boss,quality=3,stress=stress,depth_bonus=depth_bonus,mechanic_pool=POOL)
        item=replace(item,effect=focus.school)
    else:
        item=roll_item(rng,uid,lv,slot=focus.slot if rng.random()<.45 else None,region=focus.school,boss=boss,stress=stress,depth_bonus=depth_bonus,mechanic_pool=POOL)
    success=item.slot==focus.slot and (item.effect or item.setid)==focus.school
    if success:focus.miss=0;focus.acquired+=1
    else:focus.miss+=1
    item.check();assert focus.miss<HARD
    return item,success,forced
def exact_stats(p,h):
    masses=[];s=1
    for i in range(1,h+1):
        q=1 if i==h else p;masses.append(s*q);s*=1-q
    assert abs(sum(masses)-1)<1e-8
    cdf=lambda k:sum(masses[:k])
    return {'mean':sum((i+1)*x for i,x in enumerate(masses)),'p50':next(i+1 for i in range(h) if cdf(i+1)>=.5),'p90':next(i+1 for i in range(h) if cdf(i+1)>=.9),'max':h}
def main():
    rows=[]
    for stress in (False,True):
        # Quality chooses high with 5% (or 3.75% stress); conditional school and slot each include default random fallback.
        p=.05*(.75 if stress else 1)*(.45+.55/6)*(.65+.35/5)
        exact=exact_stats(p,HARD)
        xs=[];forced=0
        for seed in range(12001,17001):
            rng=random.Random(seed);f=Focus('sword',0);uid=0
            while True:
                uid+=1;item,success,hard=focused_drop(rng,uid,30,f,stress=stress)
                if success:xs.append(uid);forced+=int(hard);break
            assert uid<=HARD
        rows.append({'stress':stress,'per_item_target_prob':p,'theory_mean':exact['mean'],'theory_p50':exact['p50'],'theory_p90':exact['p90'],'theory_max':HARD,
                     'sim_mean':avg(xs),'sim_p50':quant(xs,.5),'sim_p90':quant(xs,.9),'sim_max':max(xs),'guaranteed_fraction':forced/len(xs),'samples':len(xs)})
    csv_out('focus-exact.csv',rows);print(rows)
if __name__=='__main__':main()

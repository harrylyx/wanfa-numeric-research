"""Targeted affix reforge, independent RNG keyed by immutable item, chosen target and paid attempt."""
from core import *
HARD=4; MIN_TIER=4
def choices(item,idx):
    return [k for k in AFFIXES[item.slot] if k not in {a.key for j,a in enumerate(item.affix) if j!=idx}]
def proposal(item,idx,target,attempt,seed):
    assert target in choices(item,idx) and 1<=attempt<=HARD
    rng=random.Random(address(seed,'target_wash',item.uid,idx,target,attempt))
    tier=choose(rng,G['tier_probs'])+1
    if attempt==HARD:tier=max(tier,MIN_TIER)
    val=.56*item.normalbudget()/len(item.affix)*G['tier_values'][tier-1]*rng.uniform(.9,1)
    a=list(item.affix);a[idx]=Affix(target,tier,val);out=replace(item,affix=tuple(a))
    out.check();return out
def operation(item,role,idx,target,attempt,seed):
    p=proposal(item,idx,target,attempt,seed)
    old=item_score(role,item,item.lv);new=item_score(role,p,item.lv)
    return (p if new>old else item),p.affix[idx].tier>=MIN_TIER,new/max(old,1e-8)-1
def test():
    rows=[]
    for role in ROLES:
        for seed in range(20001,21001):
            item=roll_item(random.Random(seed),seed,100,slot=0,quality=3)
            idx=min(range(len(item.affix)),key=lambda j:item.affix[j].tier)
            target=item.affix[idx].key # same-type upgrade avoids ambiguous preference.
            old=item
            if old.affix[idx].tier>=MIN_TIER:continue
            for a in range(1,HARD+1):
                item,success,delta=operation(item,role,idx,target,a,seed)
                if success:break
            rows.append(dict(role=role,seed=seed,attempts=a,success=success,delta=item_score(role,item,100)/item_score(role,old,100)-1,retained=item.affix[idx].tier,unchanged=item==old))
            assert success and item.affix[idx].tier>=MIN_TIER and item_score(role,item,100)>=item_score(role,old,100)
    csv_out('wash-test.csv',rows)
    print('target trials',len(rows),'median attempts',quant([r['attempts'] for r in rows],.5),'p90',quant([r['attempts'] for r in rows],.9),'mean gain',avg([r['delta'] for r in rows]))
if __name__=='__main__':test()

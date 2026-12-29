"""Independent bounded inbox protocol test. Synthetic item stream, not 90-day journey."""
from core import *
CAP=2000
N=10000
def simulate(mode,seed):
    rng=random.Random(seed)
    stored={};seen=set();salvaged=set();led=collections.Counter();first=set();protected=set();pending=None
    def key(i):return (i.slot,i.q,i.effect,i.setid)
    def vec(i):
        v=ratings([i],150)
        return tuple(v.get(k,0) for k in sorted(set(itertools.chain.from_iterable(AFFIXES))|set(BASE_KEYS)))
    def mark(i):
        k=(i.slot,i.effect,i.setid)
        first_kind= (i.effect or i.setid) and k not in first
        if first_kind:first.add(k)
        return bool(first_kind or i.q>=2 or i.lockindex>=0 or i.enh or any(a.key in ('haste','crit') and a.tier>=5 for a in i.affix))
    def dominates(a,b):
        return key(a)==key(b) and a.lv>=b.lv and all(x>=y-1e-12 for x,y in zip(vec(a),vec(b))) and (a.lv>b.lv or any(x>y+1e-12 for x,y in zip(vec(a),vec(b))))
    def destroy(i):
        assert i.uid not in protected and i.q<2 and i.uid not in salvaged
        salvaged.add(i.uid);led['iron']+=E['salvage_iron'][i.q];led['essence']+=E['salvage_essence'][i.q]
    for i in range(N):
        item=roll_item(rng,i,150+i//300,region=ROLES[i%len(ROLES)],depth_bonus=True)
        if i%101==0:item=replace(item,lockindex=0)
        seen.add(i)
        if mark(item):protected.add(i)
        # default: no auto destruction. opt-in: only mathematically dominated ordinary/fine same-type.
        if mode=='opt_in' and i not in protected:
            alike=[j for j in stored.values() if key(j)==key(item)]
            if any(dominates(j,item) for j in alike):destroy(item);continue
            for other in alike:
                if other.uid not in protected and dominates(item,other):
                    del stored[other.uid];destroy(other)
        if len(stored)>=CAP:
            pending=item
            break
        stored[i]=item
    assert not protected&salvaged
    assert set(stored).isdisjoint(salvaged)
    assert set(stored)|salvaged|({pending.uid} if pending else set())==seen
    return dict(mode=mode,seed=seed,attempted=len(seen),accepted=len(stored),salvaged=len(salvaged),protected=len(protected),overflow_pending=bool(pending),overflow_id=pending.uid if pending else None,iron=led['iron'],essence=led['essence'],category_counts=dict(collections.Counter(str(x.q) for x in stored.values())))
def main():
    rows=[simulate(mode,s) for mode in ('default','opt_in') for s in range(1,9)]
    (R/'inventory-results.json').write_text(json.dumps(rows,indent=2))
    for mode in ('default','opt_in'):
        r=[x for x in rows if x['mode']==mode]
        print(mode, {k:statistics.median(x[k] for x in r) for k in ('attempted','accepted','salvaged','protected','iron','essence')})
if __name__=='__main__':main()

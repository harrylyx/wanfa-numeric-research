from core import *
from pool import M,gear,LOCK
cfg=json.loads((R/'pool-holdout.json').read_text())
TEMPLATES['ward_pack']=[(230,15,15,45,2.1,'ward'),(210,15,40,15,2.0,'armor'),(180,13,15,15,2.2,'melee')]
rows=[]
for team,e,seed,(a,b) in itertools.product(cfg['teams'],cfg['enemies'],cfg['seeds'],list(itertools.permutations(M,2))):
    gearset=[gear(team[0],a),gear(team[1],b),kit(team[2],30,'damage',1)]
    x=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True),'adaptive',loadout=gearset,pet='wood' if seed%2 else 'fox')
    rows.append(dict(team='+'.join(team),enemy=e,seed=seed,build=a+b,**x))
csv_out('pool-holdout-raw.csv',rows)
scores=collections.defaultdict(dict)
for k,rs in itertools.groupby(sorted(rows,key=lambda r:(r['team'],r['enemy'],r['build'])),key=lambda r:(r['team'],r['enemy'],r['build'])):
    rr=list(rs);scores[k[2]][k[:2]]=sum(r['win'] for r in rr)*3600/sum(r['duration']+B['rest'] for r in rr)
cells=list(next(iter(scores.values())));summary=[]
for pool in cfg['candidates']:
    ids=[''.join(x) for x in itertools.permutations(pool,2)]
    def dominates(a,b):return all(scores[a][c]>=scores[b][c]-1e-8 for c in cells) and any(scores[a][c]>scores[b][c]+1e-8 for c in cells)
    front=[a for a in ids if not any(dominates(b,a) for b in ids if b!=a)];top=collections.Counter()
    for c in cells:
        v=max(scores[a][c] for a in ids);best=[a for a in ids if abs(scores[a][c]-v)<1e-8]
        for a in best:top[a]+=1/len(best)
    shares=[x/len(cells) for x in top.values()]
    summary.append(dict(pool=pool,builds=len(ids),pareto_count=len(front),pareto=front,top_share=max(shares),effective=math.exp(-sum(p*math.log(p) for p in shares)),best_mean=max(avg([scores[a][c] for c in cells]) for a in ids),winners=dict(top)))
(R/'pool-holdout-results.json').write_text(json.dumps(summary,indent=2));print('rows',len(rows),summary)

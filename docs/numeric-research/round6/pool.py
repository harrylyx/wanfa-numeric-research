"""Hold fixed total item budget and combat, vary pool cardinality post-evaluation.
All pools are predeclared all subsets of size 3,5,7. No tuning on new results."""
from core import *
from compare import load,LOCK
M=dict(zip('ABCDEFG',('echo','fracture','ember','mirror','hollow','lifeline','resonance')))
TEAMS=[('sword','thunder','array'),('poison','body','summon'),('medic','sword','body')]
ENEMIES=('pack','armor','ward','burst','purge_flank')
def gear(role,k):
    x=load(role,'full')
    return [replace(i,effect=M[k] if i.effect else None,setid=M[k] if i.setid else None) for i in x]
def run():
    rows=[]
    for team,e,seed,(k,l) in itertools.product(TEAMS,ENEMIES,range(26001,26009),list(itertools.combinations(M,2))):
        opts=[gear(team[0],k),gear(team[1],l),kit(team[2],30,'damage',1)]
        r=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True),'adaptive',loadout=opts,pet='turtle' if seed%2 else 'bird')
        rows.append({'team':'+'.join(team),'enemy':e,'seed':seed,'build':k+l,**r})
    csv_out('pool-battles.csv',rows)
    scores=collections.defaultdict(dict)
    for key,g in itertools.groupby(sorted(rows,key=lambda x:(x['team'],x['enemy'],x['build'])),key=lambda x:(x['team'],x['enemy'],x['build'])):
        rr=list(g);scores[key[2]][key[:2]]=sum(x['win'] for x in rr)*3600/sum(x['duration']+B['rest'] for x in rr)
    cells=list(next(iter(scores.values())))
    summary=[]
    for n in (3,5,7):
        for ss in itertools.combinations(M,n):
            ids=[''.join(x) for x in itertools.combinations(ss,2)]
            # Pareto vectors: all enemies/team settings wins/hour; dominance strict on at least one.
            def dominates(a,b):return all(scores[a][c]>=scores[b][c]-1e-8 for c in cells) and any(scores[a][c]>scores[b][c]+1e-8 for c in cells)
            front=[a for a in ids if not any(dominates(b,a) for b in ids if b!=a)]
            tops=collections.Counter()
            for c in cells:
                v=max(scores[a][c] for a in ids)
                best=[a for a in ids if abs(scores[a][c]-v)<1e-8]
                for a in best:tops[a]+=1/len(best)
            shares=[x/len(cells) for x in tops.values()]
            entropy=math.exp(-sum(p*math.log(p) for p in shares))
            # Average across all 15 contexts, held constant gear budget. Similarity diagnostic from pairwise score vector correlations.
            cors=[]
            for a,b in itertools.combinations(ids,2):
                va=[scores[a][c] for c in cells];vb=[scores[b][c] for c in cells]
                try:cors.append(statistics.correlation(va,vb))
                except statistics.StatisticsError:pass
            # Fixed random pool and a distinct independent targeted acquisition (one mechanism drop per trial).
            random_times=[];focus_times=[]
            for seed in range(1000):
                for focused,out in ((False,random_times),(True,focus_times)):
                    r=random.Random(address(28000+seed,n,focused));obtained=set();t=0
                    while len(obtained)<2:
                        target=0 if 0 not in obtained else 1
                        p=.45 if focused else 1/n
                        if r.random()<p:obtained.add(target)
                        t+=1
                    out.append(t)
            summary.append({'pool_n':n,'pool':''.join(ss),'build_count':len(ids),'pareto_count':len(front),'winner_count':len(tops),'top_share':max(shares),'effective_winners':entropy,'best_mean':max(avg([scores[a][c] for c in cells]) for a in ids),'avg_corr':avg(cors),'random_p50':quant(random_times,.5),'random_p90':quant(random_times,.9),'focused_p50':quant(focus_times,.5),'focused_p90':quant(focus_times,.9)})
    csv_out('pool-summary.csv',summary)
    print('rows',len(rows),'pools',len(summary))
if __name__=='__main__':run()

"""Post-screen diagnostic only. Re-evaluate all selected builds on new seeds, without refitting."""
from experiments import Q, ROOT, Raw, builds, team, stat, write, save
import json,itertools,statistics as st
from collections import Counter

def confirm():
    selected = sorted(json.loads((ROOT/'qd.json').read_text())['all-']['winners'])
    w = Raw('confirmation')
    rows, validation = [], {}
    for b in selected:
        pair,form,profile=b.split('-')
        for t,e,p in itertools.product(Q['teams'],Q['enemies'],Q['pressure']):
            party=team(t,builds(t,pair,int(form),profile))
            z=w.collect('confirmation',b,t,e,p,party,start=1270001,n=256)
            rows.append(dict(build=b,team=t,enemy=e,p=p,**stat(z)))
    w.close()
    write('confirmation',rows)
    for p in (1.6,2.2):
        scores=Counter()
        unsolved=[]
        for t,e in itertools.product(Q['teams'],Q['enemies']):
            g={x['build']:x['per_h'] for x in rows if (x['team'],x['enemy'],x['p'])==(t,e,p)}
            if not max(g.values()):
                unsolved.append([t,e])
                continue
            best=[k for k,v in g.items() if abs(v-max(g.values()))<1e-8]
            for k in best:
                scores[k]+=1/len(best)
        validation[str(p)]=dict(unresolved=unsolved, votes=scores,
            incidence={k:sum(v for b,v in scores.items() if k in b[:2])/sum(scores.values()) for k in 'ABDEF'} if scores else {},
            viable={t:sum(x['team']==t and x['p']==p and x['win']>=.6 for x in rows) for t in Q['teams']})
    save('confirmation',validation)

if __name__=='__main__': confirm()

from core import *
from compare import LOCK
from pool import M
C=json.loads((R/'qd-gates.json').read_text())
CONV=json.loads((R/'conversion-locked.json').read_text())
PROFILES={'offense':('attack','crit','pen','haste','dot','summon'),'defense':('hp','armor','res','shield','heal'),'sustain':('heal','hp','shield','res','haste'),'trigger':('haste','dot','summon','crit','shield','pen')}
def fitgear(role,mechanic,profile,lv):
    # All variants have same nominal budget and same quality pattern, valid affix slot membership.
    gear=kit(role,lv,'damage',1)
    for j in range(5):
        q=4 if j<4 else 3
        item=kit(role,lv,'damage',q)[j]
        keys=sorted(AFFIXES[j],key=lambda k:PROFILES[profile].index(k) if k in PROFILES[profile] else 100)[:G['affix_counts'][q]]
        affix=tuple(Affix(k,3,item.affix[i].points) for i,k in enumerate(keys))
        gear[j]=replace(item,affix=affix,effect=mechanic if q==3 else None,setid=mechanic if q==4 else None)
        gear[j].check()
    return gear
def one():
    rows=[]
    for team,e,seed,(a,b),prof,arm in itertools.product(C['holdout_teams'],C['holdout_enemy'],C['holdout_seeds'],list(itertools.permutations('ABDEF',2)),C['profiles'],('old','new')):
        gear=[fitgear(team[0],M[a],prof,50),fitgear(team[1],M[b],prof,50),kit(team[2],50,'damage',1)]
        x=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,conversion=CONV if arm=='new' else {}),'adaptive',level=50,anchor=50,loadout=gear,pet='turtle')
        rows.append(dict(team='+'.join(team),enemy=e,seed=seed,build=a+b+'-'+prof,arm=arm,**x))
    csv_out('qd-raw.csv',rows)
    summary=[];contexts=collections.defaultdict(dict)
    for k,rs in itertools.groupby(sorted(rows,key=lambda x:(x['arm'],x['build'])),key=lambda x:(x['arm'],x['build'])):
        rr=list(rs);win=avg([x['win'] for x in rr]);t=sum(x['duration']+B['rest'] for x in rr);net=sum(x['win'] for x in rr)*3600/t
        measures=(avg([x['hp_time_mean'] for x in rr]),sum(x['healed'] for x in rr)/t,sum(x['proc_count'] for x in rr)/t)
        cell=tuple(sum(x>=p for p in C['descriptors'][key]) for x,key in zip(measures,('survival','support_per_sec','proc_per_sec')))
        for c,ys in itertools.groupby(sorted(rr,key=lambda x:(x['team'],x['enemy'])),key=lambda x:(x['team'],x['enemy'])):
            yy=list(ys);contexts[k][c]=sum(x['win'] for x in yy)*3600/sum(x['duration']+B['rest'] for x in yy)
        summary.append(dict(arm=k[0],build=k[1],win=win,win_per_h=net,survival=measures[0],heal_per_s=measures[1],proc_per_s=measures[2],cell=str(cell),feasible=win>=.5))
    csv_out('qd-builds.csv',summary)
    result={};elite=[]
    for arm in ('old','new'):
        eligible=[x for x in summary if x['arm']==arm and x['feasible']]
        builds=[x for x in summary if x['arm']==arm]
        cells={}
        for x in eligible:
            if x['cell'] not in cells or x['win_per_h']>cells[x['cell']]['win_per_h']:cells[x['cell']]=x
        elite.extend(cells.values());top=collections.Counter()
        keys=list(next(iter(contexts.values())))
        for c in keys:
            v=max(contexts[(arm,x['build'])][c] for x in builds);best=[x['build'] for x in builds if abs(contexts[(arm,x['build'])][c]-v)<1e-8]
            for a in best:top[a]+=1/len(best)
        shares=[x/len(keys) for x in top.values()]
        result[arm]=dict(candidates=len(builds),feasible=len(eligible),coverage=len(cells),denominator=64,mean_net=avg([x['win_per_h'] for x in builds]),best_net=max(x['win_per_h'] for x in builds),top_share=max(shares),effective_winners=math.exp(-sum(p*math.log(p) for p in shares)),winners=dict(top))
    csv_out('qd-archive.csv',elite);(R/'qd-results.json').write_text(json.dumps(result,indent=2));print(result)
if __name__=='__main__':one()

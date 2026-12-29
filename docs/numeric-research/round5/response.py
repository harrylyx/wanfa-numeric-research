from core import *
GATE=json.loads((R/'gates.json').read_text())
LOCK=json.loads((R/'locked-candidate.json').read_text())['params']
KEYS=('attack','hp','armor','res','crit','haste','pen','shield','heal','dot','summon')
GROUP={'attack':'offense','crit':'offense','haste':'offense','pen':'offense','dot':'offense','summon':'offense','hp':'survival','armor':'survival','res':'survival','shield':'survival','heal':'support'}
def relevant(k,r,e):
    if k=='dot':return r=='poison'
    if k=='summon':return r=='summon'
    if k=='heal':return r=='medic'
    if k=='armor':return e in ('armor','pack','healer')
    if k=='res':return e in ('burst','ward','purge_flank')
    if k=='shield':return r in ('body','medic') or e=='burst'
    if k=='pen':return e in ('armor','ward')
    return True
def metrics(x):
    dt=x['duration']+B['rest']
    return {'progress':(1-x['enemy_hp'])*3600/dt,'survival':x['hp_time_mean'],'support':x['healed']/dt,'damage':x['damage']/dt,'alive':x['alive_time_mean'],'win':x['win'],'actor_hp':x['actor_hp'],'actor_taken':x['actor_taken'],'actor_absorbed':x['actor_absorbed']}
def utility(x,b,k):
    group=GROUP[k]
    # Prior dimensions j in comparable units. This is candidate target preference, not universal metric.
    # Progress relative; survival absolute share of HP trajectory; effective heal relative if meaningful.
    pro=(x['progress']-b['progress'])/max(1,b['progress'])
    surv=x['survival']-b['survival']
    sup=(x['support']-b['support'])/max(1,b['support'])
    if group=='offense':return pro
    if group=='survival':return surv*1.5+.25*pro
    return .5*surv+.1*sup+.25*pro
def case(partition,conv,arm):
    cfg=GATE[partition];rows=[]
    for r,e,stage,seed in itertools.product(ROLES,cfg['enemy'],cfg['stages'],cfg['seeds']):
        lv=stage['level'];q=stage['quality'];team=(r,'array','medic') if partition=='dev' else (r,'sword','body')
        # q3 legacy kit includes effect role IDs (must avoid mechanism contamination in local response).
        gear=[[replace(i,effect=None,setid=None) for i in kit(role,lv,'damage',q)] for role in team]
        for k,d in itertools.chain([('none',0)],itertools.product(KEYS,GATE['increments'])):
            # Negative perturbation only where base rating allows; no illegal negative stat.
            base_rating=ratings(gear[0],lv,conv).get(k,0)/conv.get(k,1)
            for z in ([0] if k=='none' else [d]+([-d] if base_rating>=d else [])):
                b=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,conversion=conv,rating_probe={k:z} if z else None),'adaptive',level=lv,anchor=lv,loadout=gear)
                rows.append(dict(partition=partition,arm=arm,role=r,enemy=e,lv=lv,q=q,seed=seed,attribute=k,delta=z,base_rating=base_rating,**metrics(b)))
    return rows
def calibrate(rows):
    base={(x['role'],x['enemy'],x['lv'],x['seed']):x for x in rows if x['attribute']=='none'}
    groups=collections.defaultdict(list)
    for x in rows:
        k=x['attribute'];z=x['delta']
        if k=='none' or z<=0 or not relevant(k,x['role'],x['enemy']):continue
        b=base[(x['role'],x['enemy'],x['lv'],x['seed'])]
        # Contribution per budget; retain negative values. Group averaging before taking positive median.
        groups[(k,x['role'],x['enemy'],x['lv'],z)].append(utility(x,b,k)/z)
    slopes=collections.defaultdict(list)
    for (k,r,e,l,z),a in groups.items():slopes[k].append(avg(a))
    attack=statistics.median(x for x in slopes['attack'] if x>0)
    out={};diag=[]
    for k in KEYS:
        vals=slopes[k];positive=[x for x in vals if x>.0005]
        mid=statistics.median(positive) if positive else 0
        agree=len(positive)/len(vals) if vals else 0
        reliable=agree>=.20 and mid>.0005
        # don't amplify a non-response. square root shrinks to1, cap prevents exponential inflation
        m=1 if k=='attack' or not reliable else clip(math.sqrt(attack/mid),.5,3)
        out[k]=round(m,4);diag.append(dict(attribute=k,groups=len(vals),positive_fraction=agree,median_positive=mid,reference_attack=attack,conversion=m,reliable=reliable))
    csv_out('conversion-fit.csv',diag)
    return out
def main():
    dev=case('dev',{},'old');csv_out('response-dev.csv',dev)
    conv=calibrate(dev);(R/'conversion-locked.json').write_text(json.dumps(conv,indent=2));print('locked',conv,'dev',len(dev),flush=True)
    # heldout: only evaluate +3 point arm and baseline? full multiple deltas validation required; all stages run all.
    old=case('heldout',{},'old');new=case('heldout',conv,'new');csv_out('response-heldout.csv',old+new)
    print('heldout',len(old)+len(new),flush=True)
if __name__=='__main__':main()

from core import *
from compare import LOCK
from wash import operation,HARD
CONV=json.loads((R/'conversion-locked.json').read_text())
RATES={'stone':60,'iron':15.73,'essence':20.56}
# candidate comparison at 8h source throughput (no prior balances, no spending imposed)
BUDGET={k:int(v*8) for k,v in RATES.items()}
def costs(lv):
 f=(1+lv/100)**E['cost_exponent']
 return {'stone':math.ceil(90*f),'essence':math.ceil(45*f)}, {'stone':math.ceil(160*f*1.1),'iron':math.ceil(64*f*1.1)}
def affordable(c):return all(v<=BUDGET[k] for k,v in c.items())
def spend(b,c):
 assert all(b[k]>=v for k,v in c.items())
 for k,v in c.items():b[k]-=v
def main():
 rows=[]
 for role,e,seed in itertools.product(ROLES,('armor','ward','purge_flank'),range(39001,39009)):
    team=(role,'sword','medic');lv=50
    gear=[kit(r,lv,'damage',1) for r in team]
    # Same stale legend slot, generic effect intentionally neutral for measuring stat changes.
    old=replace(kit(role,47,'damage',3)[0],effect=None)
    gear[0][0]=old
    washcost,inheritcost=costs(50);candidates={}
    candidates['baseline']=(old,{},0,True)
    # one fixed target reforge, same slot budget and original tier budget, not artificial bonus.
    idx=min(range(len(old.affix)),key=lambda j:old.affix[j].tier)
    preferred=next((x for x in PREF[role] if x in AFFIXES[0] and x not in {a.key for k,a in enumerate(old.affix) if k!=idx}),old.affix[idx].key)
    # targeted switch as alternative fixed-known desired key, keep exact tier and original affix points (same budget)
    aa=list(old.affix);aa[idx]=replace(aa[idx],key=preferred);new=replace(old,affix=tuple(aa));new.check()
    candidates['exchange_once']=(new if item_score(role,new,50)>item_score(role,old,50) else old,washcost,1,True)
    # stochastic tier target: preserve old when no improvement; spend no more than explicit 8h allowance.
    item=old;bal=dict(BUDGET);paid=collections.Counter();ok=False;a=0
    for n in range(1,HARD+1):
        if any(bal[k]<v for k,v in washcost.items()):break
        spend(bal,washcost);paid.update(washcost);a+=1
        item,ok,_=operation(item,role,idx,old.affix[idx].key,n,seed)
        if ok:break
    candidates['wash_random']=(item,dict(paid),a,ok)
    bal=dict(BUDGET);item=old;paid=collections.Counter();n=0
    while True:
        c={'essence':math.ceil(35*((1+item.lv/100)**E['cost_exponent'])*(1+item.enh)**1.35*(1+.08*item.q))}
        if any(bal[k]<v for k,v in c.items()):break
        spend(bal,c);paid.update(c);item=replace(item,enh=item.enh+1);n+=1
    candidates['enhance']=(item,dict(paid),n,n>0)
    candidates['inherit']=(replace(old,lv=lv) if affordable(inheritcost) else old,inheritcost if affordable(inheritcost) else {},int(affordable(inheritcost)),affordable(inheritcost))
    for op,(item,paid,n,ok) in candidates.items():
        item.check();assert affordable(paid)
        xx=battle(team,e,seed,dict(LOCK,r4_mechanics=True,generic_effects=True,conversion=CONV),'adaptive',level=50,anchor=50,loadout=[[item,*gear[0][1:]],*gear[1:]])
        wait=max([0]+[v/RATES[k] for k,v in paid.items()])
        rows.append(dict(role=role,enemy=e,seed=seed,operation=op,n=n,complete=ok,stone=paid.get('stone',0),iron=paid.get('iron',0),essence=paid.get('essence',0),source_wait_h=wait,**xx))
 csv_out('upgrade-raw.csv',rows)
 base={(r['role'],r['enemy'],r['seed']):r for r in rows if r['operation']=='baseline'}
 summary=[]
 for opt,rs in itertools.groupby(sorted(rows,key=lambda x:x['operation']),key=lambda x:x['operation']):
    aa=list(rs);bb=[base[(x['role'],x['enemy'],x['seed'])] for x in aa]
    def net(a):return sum(1-x['enemy_hp'] for x in a)*3600/sum(x['duration']+3 for x in a)
    summary.append(dict(operation=opt,n=len(aa),completion=avg([x['complete'] for x in aa]),mean_count=avg([x['n'] for x in aa]),mean_progress_gain=net(aa)/net(bb)-1,win_delta=avg([a['win']-b['win'] for a,b in zip(aa,bb)]),hp_delta=avg([a['hp_time_mean']-b['hp_time_mean'] for a,b in zip(aa,bb)]),wait_p50=quant([a['source_wait_h'] for a in aa],.5),wait_p90=quant([a['source_wait_h'] for a in aa],.9),actual_paid_h_mean=avg([a['source_wait_h'] for a in aa])))
 csv_out('upgrade-summary.csv',summary);print(summary)
if __name__=='__main__':main()

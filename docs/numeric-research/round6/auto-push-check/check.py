from pathlib import Path
import sys,json,csv,statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import economy as e
from core import *
R=Path(__file__).resolve().parent
C=json.loads((R/'gates.json').read_text())
e.FLOW=e.DEPTH=e.BUDGET=e.GENERIC=True
e.E.update(e.FLOW_CFG['overrides']);e.E.update(e.BUDGET_CFG['overrides'])
e.ACTIVE_CONFIG=json.loads((R.parent/'candidate-locked.json').read_text())
KINDS=('melee','pack','armor','ward','healer','burst')
class AutoJourney(e.Journey):
 def __init__(self,seed):
    super().__init__(seed,'pure_idle')
    self.trace=[];self.next_attempt=0;self.failed=None;self.last_fail_t=None;self.fallback_wins=0;self.push_n=0;self.push_fail=0;self.push_success=0;self.farm_after_fail=0
    self.initial=[list(x) for x in self.gear]
    self.farm_role='sword';self.farm_slot=0
 def try_push(self,end):
    if self.failed is not None and self.level<=self.failed['level'] and self.t<self.failed['t']+7200:
        self.next_attempt=min(self.failed['t']+7200,self.t+900);return
    start=self.t;chain=0
    while chain<3 and self.t+e.B['limit']+e.B['rest']<=end and not self.paused_full:
        floor=self.best+1
        assert floor not in self.first
        kind='burst' if floor%5==0 else KINDS[(floor-1)%6]
        cfg=e.LOCK if floor%5==0 else e.P['ordinary']
        prev=self.t;x=self.battle(floor,kind,cfg,self.rng['battle'].getrandbits(32));self.battle_exact+=1
        dt=x['duration']+e.B['rest'];self.t+=dt;self.active+=dt;self.push_n+=1;chain+=1
        self.trace.append(dict(seed=self.seed,event='push_win' if x['win'] else 'push_fail',t=self.t,level=self.level,floor=floor,best_before=self.best,window_start=start,duration=dt))
        if x['win']:
            self.push_success+=1;self.win_reward(floor,first=True,boss=floor%5==0,seconds=dt);self.level_up();self.failed=None
        else:
            self.push_fail+=1;self.losses+=1;self.ledger.record(round(self.t,3),'auto_push_loss',{})
            assert self.last_fail_t is None or self.t-self.last_fail_t>=900
            self.last_fail_t=self.t;self.failed={'floor':floor,'level':self.level,'t':self.t};break
    self.floor=max(1,self.best-1)
    assert self.best==0 or self.floor<=self.best
    self.next_attempt=self.t+900
    self.check()
 def run_until(self,until):
    while self.t<until:
        if self.t>=self.next_attempt-1e-9 and until-self.t>=e.B['limit']+e.B['rest']:
            self.try_push(until)
        if self.t>=until:break
        target=min(until,self.next_attempt if self.next_attempt>self.t else self.t+900)
        # Explicit cooldown window; regular farming still advances reward ledger.
        before=self.wins;f=self.floor;best=self.best
        if self.failed is not None:assert f<=max(1,best)
        self.farm(target-self.t,exact=(self.t<28800))
        wins=self.wins-before
        if self.failed is not None:
            self.farm_after_fail+=wins;self.fallback_wins+=wins
            if wins:self.trace.append(dict(seed=self.seed,event='fallback',t=self.t,level=self.level,floor=f,best_before=best,window_start=target,duration=0))
        assert self.t<=until+1e-8
        assert self.gear==self.initial and self.roles==['sword','thunder','array']
        assert not self.ledger.sinks and self.crafts==self.washes==self.enh==self.refits==self.upgrades==0
        assert self.ledger.ops['first_clear']==len(self.first)
        assert len(self.first)==self.best
        self.check()
 def out(self,h,policy):
    return dict(seed=self.seed,policy=policy,hours=h,best=self.best,level=self.level,farm_floor=self.floor,wins=self.wins,losses=self.losses,push_attempts=self.push_n,push_success=self.push_success,push_fail=self.push_fail,fallback_wins=self.fallback_wins,first_rewards=self.ledger.ops['first_clear'],stone=self.ledger.bal['stone'],iron=self.ledger.bal['iron'],essence=self.ledger.bal['essence'],drops=self.drops,cold=len(self.cold.ids),ledger_hash=self.ledger.checksum,gear_unchanged=self.gear==self.initial,paid=sum(self.ledger.sinks.values()),actual_active_seconds=self.active,exact_fights=self.battle_exact,sampled_fights=self.battle_sample,replayed_fights=self.battle_replay)
def main():
 rows=[];trace=[]
 for seed in C['seeds']:
    auto=AutoJourney(seed);idle=AutoJourney(seed)
    idle.next_attempt=10**9 # control never pushes, original pure_idle fixed floor
    for h in C['horizons_hours']:
        auto.run_until(h*3600);idle.run_until(h*3600)
        rows+=[auto.out(h,'auto_push'),idle.out(h,'fixed_floor_control')]
    trace+=auto.trace
    assert auto.best>1 and auto.push_fail>0 and auto.fallback_wins>0
    fail_indices=[i for i,r in enumerate(auto.trace) if r['event']=='push_fail']
    assert any(any(r['event']=='fallback' for r in auto.trace[i+1:j]) for i,j in zip(fail_indices,fail_indices[1:])), 'no fallback between failed attempts'
    print(seed,'auto best',auto.best,'level',auto.level,'fail',auto.push_fail,'fallback wins',auto.fallback_wins,'control floor',idle.best,flush=True)
 for name,data in [('snapshots.csv',rows),('trace.csv',trace)]:
    with (R/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=data[0].keys());w.writeheader();w.writerows(data)
 print('finished',len(rows),'snapshots',len(trace),'trace rows')
if __name__=='__main__':main()

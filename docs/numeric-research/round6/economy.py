"""r3 exact resource ledger and item operations. Long sessions use empirical renewal replay
from actual battle engine, not a prediction or the production engine."""
from core import *
import heapq,time
from focus import Focus,focused_drop,HARD,POOL,TARGET
from wash import operation,MIN_TIER,HARD as WASH_HARD
from archive import Archive,HOT,eligible,dominance
from concentrate import concentrate
UPGRADE_CFG=json.loads((R/'upgrade-policy.json').read_text())
FLOW=False
DEPTH=False
BUDGET=False
GENERIC=False
GENERIC_MAP=json.loads((R/"event-mechanics.json").read_text())["legacy_map"]

CANDIDATE_FILE=R/'candidate-locked.json'
FLOW_CFG=json.loads((R/'economy-flow-candidate.json').read_text())
BUDGET_CFG=json.loads((R/'economy-budget-candidate.json').read_text())
LOCK=json.loads((R/'locked-candidate.json').read_text())['params']
STEPS=(3600,28800,86400,604800,2592000,7776000)
MODELS={'pure_idle':{'visits':1,'actions':False,'style':'adaptive','adverse':False},
 'collector':{'visits':1,'actions':True,'style':'adaptive','adverse':False},
 'active':{'visits':2,'actions':True,'style':'adaptive','adverse':False},
 'low_luck_stress':{'visits':2,'actions':True,'style':'adaptive','adverse':True}}
class Ledger:
    def __init__(self):
        self.bal=collections.Counter();self.sources=collections.Counter();self.sinks=collections.Counter();self.ops=collections.Counter();self.n=0;self.history=[];self.checksum=0
    def record(self,t,kind,deltas):
        assert all(isinstance(v,int) for v in deltas.values())
        assert all(self.bal[k]+v>=0 for k,v in deltas.items()),(kind,dict(deltas),dict(self.bal))
        self.n+=1;self.ops[kind]+=1
        for k,v in deltas.items():
            self.bal[k]+=v
            if v>0:self.sources[k]+=v
            elif v<0:self.sinks[k]-=v
        self.checksum=(self.checksum*1664525+1013904223+self.n+sum(deltas.values()))&0xffffffff
        if len(self.history)<25:self.history.append({'event_id':self.n,'time':t,'kind':kind,'delta':dict(deltas)})
    def affordable(self,cost):return all(self.bal[k]>=v for k,v in cost.items())
    def verify(self):
        assert all(self.bal[k]==self.sources[k]-self.sinks[k] and self.bal[k]>=0 for k in self.bal)
def cost_scale(floor):return (1+floor/100)**E['cost_exponent']
def price_craft(floor):f=cost_scale(floor);return {'stone':math.ceil(E['craft_stone']*f),'iron':math.ceil(E['craft_iron']*f)}
def price_enhance(item):return {'essence':math.ceil(E['enhance_essence']*cost_scale(item.lv)*(1+item.enh)**1.35*(1+.08*item.q))}
def price_reforge(item):f=cost_scale(item.lv);return {k:math.ceil(v*f) for k,v in UPGRADE_CFG['price'].items()}
def logitem(item):return (item.uid,item.slot,item.lv,item.q,item.enh,[(a.key,a.tier,round(a.points,8)) for a in item.affix],item.effect,item.setid)
class Journey:
    def __init__(self,seed,policy):
        self.seed=seed;self.policy=policy;self.opt=MODELS[policy];self.t=0;self.active=0;self.uid=0;self.ledger=Ledger();self.level=1;self.xp=0;self.floor=1;self.best=0;self.first=set();self.roles=['sword','thunder','array'];self.pet='none';self.stars={k:0 for k in ROLES};self.owned=set(self.roles);self.pets=set();self.focus_states={};self.focus_hits=0;self.focus_hard=0;self.focus_max_counter=0;self.pet_stars={k:0 for k in PET};self.token_credit={'companion':0.,'pet':0.};self.pity={'companion':0,'pet':0};self.guarantee={'companion':False,'pet':False};self.draws={'companion':0,'pet':0};self.targets={'companion':0,'pet':0}
        self.bag={};self.cold=Archive();self.destroyed=set();self.protected=set();self.best_cat={};self.paused_full=False;self.blocked_seconds=0.;self.hot_index={};self.hot_priority=[];self.setheap=collections.defaultdict(list);self.heap=collections.defaultdict(list);self.low_best={};self.candidate_scores={}
        self.rng={k:random.Random(address(seed,k)) for k in ['loot','craft','reforge','companion','pet','replay','battle']}
        self.wash_state={};self.wash_success=0;self.wash_gains=[];self.wash_attempt_lengths=[];self.wash_preview_gains=[];self.wash_audits=[];self.equip_audits=[];self.gear=[];self.upgrades=0;self.last_upgrade=None;self.upgrade_checked=0;self.equip_delta=[];self.wins=0;self.losses=0;self.drops=0;self.salvages=0;self.crafts=0;self.washes=0;self.enh=0;self.refits=0;self.escrow_peak=0;self.session_peak=0;self.first_times={k:None for k in ['item_opportunity','item_equipped','craft_available','enhance_available','reforge_available','craft_used','enhance_used','reforge_used','companion_target','pet_target','focus_first_item','set2_first','set4_first']}
        self.first_draw={'companion':None,'pet':None};self.max_quality_seen=0;self.mech_collected=0;self.set_collected=0;self.bag_peak=0;self.bag_peak_session=0;self.battle_exact=0;self.battle_sample=0;self.battle_replay=0;self.remainder=collections.Counter();self.opportunity_events=collections.Counter();self.progress_log=[]
        for i,role in enumerate(self.roles):
            self.gear.append([roll_item(self.rng['loot'],self.nextuid(),1,slot=j,quality=0,starter=True) for j in range(6)])
            self.protected.update(x.uid for x in self.gear[-1])
        self.ledger.record(0,'starter_items',{})
    def nextuid(self):
        self.uid+=1;return self.uid
    def check(self):
        assert len(self.gear)==len(self.roles)==3 and all(len(x)==6 for x in self.gear)
        equipped=[i.uid for g in self.gear for i in g]
        assert len(set(equipped))==18 and not any(i in self.bag for i in equipped)
        for g in self.gear:
            for slot,i in enumerate(g):assert i.slot==slot;i.check()
        self.ledger.verify()
        eq=set(equipped);hot=set(self.bag);cold=self.cold.ids
        assert len(hot)<=HOT and not (eq&hot or eq&cold or hot&cold or self.destroyed&(eq|hot|cold))
        assert len(eq|hot|cold|self.destroyed)==self.uid
        assert self.destroyed.isdisjoint(self.protected) and set(self.cold.locations)==cold
    def stamp(self,event):
        if self.first_times[event] is None:self.first_times[event]=round(self.t,3)
    def score(self,role,item):
        # Relative comparability at anchor1; gear multiplier and reserved mechanism use same scale in heuristic.
        key=(role,item.uid,item.lv,item.q,item.enh,item.affix)
        # item.affix immutable and hashable, side cache max size capped per session to avoid stale memory.
        if key not in self.candidate_scores:self.candidate_scores[key]=item_score(role,item,1,'adaptive')
        return self.candidate_scores[key]
    def salvage(self,item,reason='salvage'):
        # Enhanced item's salvage never reimburses enhancement essences; no free upgrade/degrade loops.
        delta={}
        for key in ('iron','essence'):
            raw=E['salvage_'+key][item.q]*(BUDGET_CFG['salvage_credit'] if BUDGET else 1)+self.remainder['salvage_'+key]
            v=math.floor(raw+1e-10);self.remainder['salvage_'+key]=raw-v;delta[key]=v
        self.ledger.record(round(self.t,3),reason,delta)
        self.salvages+=1
        assert eligible(item) and item.uid not in self.protected and item.uid not in self.destroyed
        self.destroyed.add(item.uid)
    def popbag(self,uid):
        self.hot_index.pop(uid,None);return self.bag.pop(uid,None)
    def store(self,item,force_hot=False):
        # Candidate research policy: active visitors explicitly opt in to strictly safe lower-quality screening;
        # pure idle has no authorization. Every item is owned by gear, hot bag, immutable archive, or ledger salvage.
        if not eligible(item):self.protected.add(item.uid)
        if not self.opt['actions'] and not force_hot:
            if self.first_times['item_opportunity'] is None and any(self.score(role,item)>=1.05*self.score(role,self.gear[i][item.slot]) for i,role in enumerate(self.roles)):self.stamp('item_opportunity')
            if not self.cold.add(item,protected=item.uid in self.protected):self.paused_full=True
            self.escrow_peak=max(self.escrow_peak,len(self.cold.ids))
            return
        for i,role in enumerate(self.roles):
            if self.score(role,item)>=1.05*self.score(role,self.gear[i][item.slot]):self.stamp('item_opportunity')
        cat=(item.slot,item.q,tuple(sorted(a.key for a in item.affix)))
        prev=self.bag.get(self.best_cat.get(cat,-1))
        if prev and item.uid not in self.protected and dominance(prev,item):self.salvage(item,'strict_dominated');return
        if prev and dominance(item,prev) and eligible(prev) and prev.uid not in self.protected:
            self.popbag(prev.uid);self.salvage(prev,'strict_dominated_swap')
        # retain the best recent per slot/role using heap. Moving to archive never destroys item.
        priority=max(self.score(role,item) for role in self.roles)
        if item.setid:priority*=1.18
        if len(self.bag)>=HOT:
            while self.hot_priority and self.hot_priority[0][1] not in self.bag:heapq.heappop(self.hot_priority)
            low,uid=self.hot_priority[0]
            if priority<=low:
                if not self.cold.add(item,protected=item.uid in self.protected):self.paused_full=True
                return
            heapq.heappop(self.hot_priority);victim=self.popbag(uid)
            if not self.cold.add(victim,protected=victim.uid in self.protected):self.paused_full=True
        self.bag[item.uid]=item;self.hot_index[item.uid]=priority;heapq.heappush(self.hot_priority,(priority,item.uid))
        self.best_cat[cat]=item.uid
        if item.setid:heapq.heappush(self.setheap[(item.setid,item.slot)],(-self.score(item.setid,item),item.uid))
        for role in self.roles:heapq.heappush(self.heap[(role,item.slot)],(-self.score(role,item),item.uid))
        self.escrow_peak=max(self.escrow_peak,len(self.bag)+len(self.cold.ids))
        self.session_peak=max(self.session_peak,len(self.bag)+len(self.cold.ids))
    def claim_from_cold(self,bid,offset,request_id):
        if len(self.bag)>=HOT:return 'hot_full'
        item=self.cold.claim(bid,offset,request_id)
        if item is None:return 'no_change'
        # explicit player claim must not itself trigger automatic salvage.
        self.protected.add(item.uid);self.store(item,force_hot=True);self.ledger.record(round(self.t,3),'claim_cold',{})
        if self.paused_full and self.cold.resume_pending():self.paused_full=False;self.ledger.record(round(self.t,3),'archive_resumed',{})
        self.check();return 'claimed'
    def receive(self,item):
        self.drops+=1;self.max_quality_seen=max(self.max_quality_seen,item.q)
        self.mech_collected+=int(item.effect is not None);self.set_collected+=int(item.setid is not None)
        self.ledger.record(round(self.t,3),'drop_item',{})
        self.store(item)
    def top(self,role,slot):
        q=self.heap[(role,slot)]
        while q and q[0][1] not in self.bag:heapq.heappop(q)
        return self.bag[q[0][1]] if q else None
    def equip(self,i,slot,item):
        role=self.roles[i];old=self.gear[i][slot]
        if self.score(role,item)<1.05*self.score(role,old):return False
        self.popbag(item.uid);self.gear[i][slot]=item;self.protected.add(item.uid);self.ledger.record(round(self.t,3),'equip',{})
        self.equip_delta.append(self.score(role,item)/max(1e-12,self.score(role,old))-1);self.upgrades+=1;self.last_upgrade=self.t;self.stamp('item_equipped')
        # preserve high-value item even if unequipped; release only if candidate safe status below thresholds.
        self.store(old)
        return True
    def equip_best(self):
        before=[list(g) for g in self.gear]
        # 18 independent physical slots, one item ID may not equip two heroes.
        for i,role in enumerate(self.roles):
            for slot in range(6):
                item=self.top(role,slot)
                if item:self.equip(i,slot,item)
        for i,role in enumerate(self.roles):
            goal=TARGET[role]
            count=sum(x.setid==goal for x in self.gear[i])
            for need in (4,2):
                if count>=need:break
                opts=[]
                for slot,old in enumerate(self.gear[i]):
                    if old.setid==goal:continue
                    h=self.setheap[(goal,slot)]
                    while h and h[0][1] not in self.bag:heapq.heappop(h)
                    if h:
                        x=self.bag[h[0][1]]
                        if x.lv>=self.floor-4 and self.score(role,x)>=.85*self.score(role,old):opts.append((slot,x))
                if len(opts)>=need-count:
                    for slot,x in opts[:need-count]:
                        old=self.gear[i][slot];self.popbag(x.uid);self.gear[i][slot]=x;self.protected.add(x.uid);self.store(old)
                        self.ledger.record(round(self.t,3),'equip_set',{});self.last_upgrade=self.t
                    count=sum(x.setid==goal for x in self.gear[i]);break
            if count>=2:self.stamp('set2_first')
            if count>=4:self.stamp('set4_first')
        if before!=self.gear:
            seed=[address(self.seed,'equip_audit',round(self.t,3),self.upgrades)]
            a=self.preview(before,seeds=seed);b=self.preview(self.gear,seeds=seed)
            self.equip_audits.append((b[0]/max(1,a[0])-1,b[1]-a[1],b[2]-a[2]))
    def weakest(self):
        return min(itertools.product(range(3),range(6)),key=lambda x:self.score(self.roles[x[0]],self.gear[x[0]][x[1]])/max(.1,rel(max(self.floor,1),1)*G['budget_by_slot'][x[1]]))
    def cheapest_enhance(self):
        # best value/essence among actual equipped items. Favor recent equipment to avoid reinforcing obsolete gear.
        return max(itertools.product(range(3),range(6)),key=lambda x:self.score(self.roles[x[0]],self.gear[x[0]][x[1]])*.15/(1+self.gear[x[0]][x[1]].enh)/price_enhance(self.gear[x[0]][x[1]])['essence']/rel(max(1,self.floor),1))
    def wash_candidate(self):
        return min(itertools.product(range(3),range(6)),key=lambda x:(self.gear[x[0]][x[1]].lv<self.floor-4, self.gear[x[0]][x[1]].q<2, min(a.tier for a in self.gear[x[0]][x[1]].affix)))
    def available(self):
        if self.ledger.affordable(price_craft(self.floor)):self.stamp('craft_available')
        i,j=self.cheapest_enhance()
        if self.ledger.affordable(price_enhance(self.gear[i][j])):self.stamp('enhance_available')
        i,j=self.wash_candidate()
        if self.ledger.affordable(price_reforge(self.gear[i][j])):self.stamp('reforge_available')
    def forge(self):
        i,j=self.weakest();role=self.roles[i];old=self.gear[i][j]
        if old.lv>=self.floor and old.q>=2:return False
        price=price_craft(self.floor)
        if not self.ledger.affordable(price):return False
        self.ledger.record(round(self.t,3),'craft',{k:-v for k,v in price.items()});self.crafts+=1;self.stamp('craft_used')
        item=roll_item(self.rng['craft'],self.nextuid(),self.floor,slot=j,region=TARGET[role],stress=self.opt['adverse'],depth_bonus=DEPTH,mechanic_pool=POOL)
        self.store(item)
        if item.uid in self.bag:self.equip(i,j,item)
        return True
    def inherit(self):
        if not BUDGET:return False
        choices=[]
        for i,j in itertools.product(range(3),range(6)):
            role=self.roles[i];item=self.gear[i][j];lag=self.floor-item.lv
            if lag<BUDGET_CFG['inherit_level_lag_min']:continue
            if item.effect!=TARGET[role] and item.setid!=TARGET[role] and not any(a.tier==5 for a in item.affix):continue
            new=replace(item,lv=self.floor);new.check()
            gain=self.score(role,new)/max(1e-12,self.score(role,item))-1
            if gain>=.05:choices.append((gain,i,j,new,lag))
        if not choices:return False
        gain,i,j,new,lag=max(choices,key=lambda x:x[0])
        cost={k:math.ceil(v*(1+.1*math.log1p(lag))) for k,v in price_craft(self.floor).items()}
        if not self.ledger.affordable(cost):return False
        self.ledger.record(round(self.t,3),'inherit_lv',{k:-v for k,v in cost.items()});self.refits+=1
        self.gear[i][j]=new;self.last_upgrade=self.t;self.equip_delta.append(gain)
        return True
    def enhance(self):
        i,j=self.cheapest_enhance();old=self.gear[i][j];role=self.roles[i];cost=price_enhance(old)
        if old.lv<self.floor-4 or not self.ledger.affordable(cost):return False
        self.ledger.record(round(self.t,3),'enhance',{k:-v for k,v in cost.items()});self.enh+=1;self.stamp('enhance_used')
        self.gear[i][j]=replace(old,enh=old.enh+1);self.last_upgrade=self.t;return True
    def preview(self,gear,floor=None,seeds=None):
        f=floor or self.floor;kind=('melee','pack','armor','ward','healer','burst')[(f-1)%6]
        p=LOCK
        vals=[self.battle(f,kind,p,z,loadout=gear) for z in seeds]
        return (sum(1-x['enemy_hp'] for x in vals)*3600/sum(x['duration']+3 for x in vals),avg(x['hp_time_mean'] for x in vals),avg(x['win'] for x in vals))
    def reforge(self):
        options=[]
        for i,j in itertools.product(range(3),range(6)):
            role=self.roles[i];old=self.gear[i][j]
            if old.lv<self.floor-4 or old.q<2 or old.lockindex>=0:continue
            target=next((k for k in PREF[role] if k in AFFIXES[j]),AFFIXES[j][0])
            new=concentrate(old,target)
            if not new:continue
            cost={k:math.ceil(v*cost_scale(old.lv)) for k,v in UPGRADE_CFG['price'].items()}
            if not self.ledger.affordable(cost):continue
            proxy=self.score(role,new)/max(1e-8,self.score(role,old))-1
            options.append((proxy,i,j,new,cost))
        if not options:return False
        seeds=[address(self.seed,'refit_preview',round(self.t,3),n) for n in range(2)]
        base=self.preview(self.gear,seeds=seeds);best=None
        for _,i,j,new,cost in sorted(options,reverse=True,key=lambda x:x[0])[:3]:
            gear=[list(x) for x in self.gear];gear[i][j]=new
            perf=self.preview(gear,seeds=seeds)
            progress=perf[0]/max(1,base[0])-1;hp=perf[1]-base[1];wins=perf[2]-base[2]
            if progress<-.10 or not(progress>=.03 or hp>=.03 or wins>=.25):continue
            val=progress+max(0,hp)+max(0,wins)
            if best is None or val>best[0]:best=(val,i,j,new,cost,progress,hp,wins,gear)
        if best is None:return False
        _,i,j,new,cost,progress,hp,wins,gear=best
        auditseed=[address(self.seed,'refit_audit',round(self.t,3))]
        aa=self.preview(self.gear,seeds=auditseed);bb=self.preview(gear,seeds=auditseed)
        self.wash_audits.append((bb[0]/max(1,aa[0])-1,bb[1]-aa[1],bb[2]-aa[2]))
        self.ledger.record(round(self.t,3),'target_concentrate',{k:-v for k,v in cost.items()});self.washes+=1;self.wash_success+=1;self.stamp('reforge_used')
        self.gear[i][j]=new;self.wash_gains.append(progress);self.wash_preview_gains.append(max(progress,hp,wins));self.last_upgrade=self.t
        return True
    def recruit(self,pool):
        tok=pool+'_tokens';rng=self.rng[pool];conf=P['gacha'][pool]
        while self.ledger.bal[tok]:
            cnt=self.pity[pool];p=1 if cnt==conf['hard']-1 else min(1,conf['base']+max(0,cnt-conf['soft_start']+1)*conf['slope'])
            assert 0<=cnt<conf['hard']
            self.draws[pool]+=1
            if self.first_draw[pool] is None:self.first_draw[pool]=self.t
            self.ledger.record(round(self.t,3),'draw_'+pool,{tok:-1})
            if rng.random()<p:
                target_id='medic' if pool=='companion' else 'turtle'
                if self.guarantee[pool] or rng.random()<conf['target']:
                    chosen=target_id;self.guarantee[pool]=False;self.targets[pool]+=1;self.stamp(pool+'_target')
                else:
                    choices=[x for x in (ROLES if pool=='companion' else PET[1:]) if x!=target_id];chosen=rng.choice(choices);self.guarantee[pool]=True
                self.pity[pool]=0
                own=self.owned if pool=='companion' else self.pets
                if chosen in own:self.ledger.record(round(self.t,3),'duplicate_'+pool,{pool+'_shard_'+chosen:5})
                else:own.add(chosen);self.ledger.record(round(self.t,3),'unlock_'+pool,{})
            else:
                self.pity[pool]+=1
                # Ordinary acquisition still useful: targeted pool-exclusive fragments, same no-pay ledger.
                chosen=rng.choice(ROLES if pool=='companion' else PET[1:])
                self.ledger.record(round(self.t,3),'low_pull_'+pool,{pool+'_shard_'+chosen:1})
        if pool=='companion':
            # No transfer of equipment IDs outside 18 slots: candidate shared loadout follows role swap.
            if 'medic' in self.owned and self.policy!='pure_idle' and self.level>=12:
                self.roles[2]='medic'
            for role in sorted(self.owned):
                key='companion_shard_'+role;cost=6+4*self.stars[role]
                if self.stars[role]<5 and self.ledger.bal[key]>=cost:
                    self.ledger.record(round(self.t,3),'companion_star',{key:-cost});self.stars[role]+=1
        else:
            if 'turtle' in self.pets:self.pet='turtle'
            elif self.pets:self.pet=sorted(self.pets)[0]
            for pet in sorted(self.pets):
                key='pet_shard_'+pet;cost=6+3*self.pet_stars[pet]
                if self.pet_stars[pet]<5 and self.ledger.bal[key]>=cost:
                    self.ledger.record(round(self.t,3),'pet_rank',{key:-cost});self.pet_stars[pet]+=1
    def level_up(self):
        while self.xp>=E['xp_base']+E['xp_linear']*(self.level-1):
            self.xp-=E['xp_base']+E['xp_linear']*(self.level-1);self.level+=1
    def win_reward(self,floor,first=False,boss=False,seconds=0):
        self.wins+=1
        factor=(1+floor/100)**E['reward_exponent'];delta={}
        credit=1.0
        if FLOW:
            credit0=min(1,max(0,seconds/FLOW_CFG['material_time_basis_seconds']))
            credit=credit0*(1+FLOW_CFG['speed_rate_bonus_cap']*(1-credit0))
        for key,rate in [('stone',E['stone_per_win']),('iron',E['iron_per_win']),('essence',E['essence_per_win'])]:
            val=rate*(factor if key!='essence' else 1)*(1.5 if boss else 1)*credit+self.remainder[key]
            n=math.floor(val);self.remainder[key]=val-n;delta[key]=n
        xp0=E['xp_per_win']*(2 if boss else 1)*credit
        if FLOW:xp0/= (1+max(0,self.level-floor)/FLOW_CFG['xp_low_floor_scale'])**FLOW_CFG['xp_low_floor_exponent']
        xp0+=self.remainder['xp'];xp_add=math.floor(xp0);self.remainder['xp']=xp0-xp_add;self.xp+=xp_add
        for pool in ('companion','pet'):
            self.token_credit[pool]+=seconds
            limit=E[pool+'_token_seconds'];n=int(self.token_credit[pool]//limit)
            if n:self.token_credit[pool]-=n*limit;delta[pool+'_tokens']=n
        if first:
            assert floor not in self.first
            self.first.add(floor);self.best=max(floor,self.best);delta['stone']+=10
            if floor%5==0:delta['companion_tokens']=delta.get('companion_tokens',0)+E['companion_first_boss_tokens']
            if floor%10==0:delta['pet_tokens']=delta.get('pet_tokens',0)+E['pet_first_boss_tokens']
        self.ledger.record(round(self.t,3),'first_clear' if first else 'repeat_win',delta)
        if BUDGET and first and floor==BUDGET_CFG['tutorial_reward_floor']:
            grant=collections.Counter(price_craft(1));grant.update(price_reforge(self.gear[0][0]));grant.update(price_enhance(self.gear[0][0]))
            self.ledger.record(round(self.t,3),'tutorial_once_after_win',dict(grant))
        chance=G['drop_probability']*(.75 if self.opt['adverse'] else 1)
        if FLOW:
            d0=min(1,max(0,seconds/FLOW_CFG['drop_time_basis_seconds']))
            chance*=d0*(1+FLOW_CFG['speed_rate_bonus_cap']*(1-d0))
        if boss or self.rng['loot'].random()<chance:
            rng=self.rng['loot'];slot=None;region=None
            if FLOW:
                k=(self.farm_role,self.farm_slot) if self.opt['actions'] else ('sword',0)
                focus=self.focus_states.setdefault(k,Focus(k[0],k[1]))
                item,hit,hard=focused_drop(rng,self.nextuid(),floor,focus,boss,stress=self.opt['adverse'],depth_bonus=DEPTH)
                self.focus_hits+=int(hit);self.focus_hard+=int(hard);
                if hit:self.stamp('focus_first_item')
                self.focus_max_counter=max(self.focus_max_counter,focus.miss)
                self.receive(item)
            else:
                if self.opt['actions']:
                    slot=self.farm_slot if rng.random()<.45 else None;region=self.farm_role
                self.receive(roll_item(rng,self.nextuid(),floor,slot,region,boss,stress=self.opt['adverse']))
        # Track *first* opportunity using cheap minimums; more detailed true target affordability after sessions.
        if self.first_times['craft_available'] is None and self.ledger.affordable(price_craft(self.floor)):self.stamp('craft_available')
        # starter gear lv1: these are exact minimum available operation cost, later record actual targeted cost.
        if self.first_times['enhance_available'] is None and self.ledger.bal['essence']>=min(price_enhance(i)['essence'] for g in self.gear for i in g):self.stamp('enhance_available')
        if self.first_times['reforge_available'] is None and any(self.ledger.affordable(price_reforge(i)) for g in self.gear for i in g):self.stamp('reforge_available')
    def battle(self,floor,kind,params,seed,loadout=None):
        gear=loadout if loadout is not None else self.gear
        if GENERIC:
            gear=[[replace(i,effect=GENERIC_MAP.get(i.effect),setid=GENERIC_MAP.get(i.setid)) for i in g] for g in gear]
        return battle(tuple(self.roles),kind,seed,dict(params,r4_mechanics=True,generic_effects=GENERIC,event_clock=True,conversion=ACTIVE_CONFIG.get('conversion',{}),special_channels=ACTIVE_CONFIG.get('special',{})),self.opt['style'],self.level,floor,gear,self.pet,[self.stars[x] for x in self.roles],self.pet_stars[self.pet])
    def farm(self,seconds,exact=False):
        end=self.t+seconds;start=self.t
        if self.paused_full:
            self.blocked_seconds+=seconds;self.ledger.record(round(self.t,3),'archive_full_paused',{});self.t=end;return
        reserve=min(600,max(90,seconds*.10)) if self.opt['actions'] else 0
        farm_end=end-reserve
        farm=max(1,self.floor);kind=('melee','pack','armor','ward','healer','burst')[(farm-1)%6]
        # Config is frozen during this session; apply accumulated cultivation XP on next interaction/session.
        self.farm_role,self.farm_slot=TARGET[self.roles[self.weakest()[0]]],self.weakest()[1] if self.opt['actions'] else 0
        samples=[]
        if not exact:
            for _ in range(12):
                samples.append(self.battle(farm,kind,P['ordinary'],self.rng['battle'].getrandbits(32)));self.battle_sample+=1
        bag_start=len(self.bag)
        while self.t<farm_end and not self.paused_full:
            if exact:
                r=self.battle(farm,kind,P['ordinary'],self.rng['battle'].getrandbits(32));self.battle_exact+=1
            else:r=self.rng['replay'].choice(samples);self.battle_replay+=1
            dt=r['duration']+B['rest']
            if self.t+dt>farm_end:break
            self.t+=dt;self.active+=dt
            if r['win']:self.win_reward(farm,first=(farm not in self.first),boss=False,seconds=dt)
            else:self.losses+=1;self.ledger.record(round(self.t,3),'farm_loss',{})
        if self.paused_full:self.blocked_seconds+=max(0,end-self.t)
        self.t=farm_end
        self.bag_peak_session=max(self.bag_peak_session,max(0,len(self.bag)-bag_start))
        self.bag_peak=max(self.bag_peak,len(self.bag))
        # Session escrow bounded by absolute max arrivals for the session, preserved no silent deletion.
        assert max(0,len(self.bag)-bag_start)<=math.floor(seconds/(B['dt']+B['rest']))+1
        self.level_up();self.cold.flush()
        if self.opt['actions'] and not self.paused_full:self.interact(end)
        self.t=end
        self.check()
        # Cached scores limited to a session; heap uses immutable item score and lazy removal.
        self.candidate_scores={}
        self.cold.flush()
        # cleanup hot heap to bound stale rows
        self.hot_priority=[(x,uid) for uid,x in self.hot_index.items()];heapq.heapify(self.hot_priority)
        self.heap=collections.defaultdict(list);self.setheap=collections.defaultdict(list)
        for x in self.bag.values():
            if x.setid:heapq.heappush(self.setheap[(x.setid,x.slot)],(-self.score(x.setid,x),x.uid))
            for role in self.roles:heapq.heappush(self.heap[(role,x.slot)],(-self.score(role,x),x.uid))
        self.progress_log.append({'time':self.t,'floor':self.floor,'best':self.best,'level':self.level,'wins':self.wins,'losses':self.losses})
    def interact(self,deadline):
        self.equip_best();self.available()
        # Voluntary agent: targeted 1 or 2 weak-slot attempts, finite budget at each visit, and actual purchased effect.
        # Optional reserve policy: at most one wash attempted before general upgrades;
        # pursue current target only if still equipped, otherwise retain everything.
        # No debit for a non-eligible desired affix; improve or keep, no compulsory sink.
        for _ in range(2 if self.policy in ('active','low_luck_stress') else 1):
            if not self.inherit():self.forge()
            self.enhance()
        self.reforge()
        self.recruit('companion');self.recruit('pet')
        # Recompute role-indexed heaps if recruitment changed composition, so new role candidates available.
        if self.roles[2]=='medic' and not any(k[0]=='medic' for k in self.heap):
            for item in self.bag.values():heapq.heappush(self.heap[('medic',item.slot)],(-self.score('medic',item),item.uid))
        self.equip_best()
        # Candidate push loop separate from repeat farm; all first clear rewards idempotent.
        for _ in range(10):
            if self.paused_full or deadline-self.t<B['limit']+B['rest']:break
            f=self.best+1;kind=('melee','pack','armor','ward','healer','burst')[(f-1)%6]
            if f%5==0:kind='burst'
            p=LOCK if f%5==0 else P['ordinary']
            rr=self.battle(f,kind,p,self.rng['battle'].getrandbits(32));self.battle_exact+=1
            dt=rr['duration']+B['rest'];self.active+=dt;self.t+=dt
            if rr['win']:
                self.win_reward(f,first=True,boss=f%5==0,seconds=dt);self.level_up();self.floor=max(1,self.best-1)
            else:self.losses+=1;self.ledger.record(round(self.t,3),'push_loss',{});break
        self.check()
    def snapshot(self,at):
        i,j=self.cheapest_enhance();k,l=self.wash_candidate()
        craft=price_craft(self.floor);enh=price_enhance(self.gear[i][j]);wash=price_reforge(self.gear[k][l]);b=self.ledger.bal
        source=self.ledger.sources
        def wait(cost):return max(max(0,cost[r]-b[r])/(source[r]/max(1,self.active)) if source[r]>0 else (0 if b[r]>=cost[r] else 1e20) for r in cost)
        def ops(cost):return min(b[r]/cost[r] for r in cost)
        return {'policy':self.policy,'seed':self.seed,'calendar_s':at,'active_s':self.active,'level':self.level,'floor':self.floor,'best':self.best,'wins':self.wins,'losses':self.losses,'drops':self.drops,'salvage':self.salvages,'gear_updates':self.upgrades,'enhancements':self.enh,'crafts':self.crafts,'washes':self.washes,'wash_success':self.wash_success,'wash_gain_mean':avg(self.wash_gains),'wash_audit_n':len(self.wash_audits),'wash_audit_mean':avg([x[0] for x in self.wash_audits]),'wash_audit_useful':avg([x[0]>=.03 or x[1]>=.03 or x[2]>0 for x in self.wash_audits]),'equip_audit_n':len(self.equip_audits),'equip_audit_mean':avg([x[0] for x in self.equip_audits]),'equip_audit_useful':avg([x[0]>=.03 or x[1]>=.03 or x[2]>0 for x in self.equip_audits]),'wash_attempt_p90':quant(self.wash_attempt_lengths,.9) or 0,'inheritances':self.refits,'gear_avg_lv':avg([i.lv for g in self.gear for i in g]),'bag':len(self.bag),'cold':len(self.cold.ids),'cold_bytes':self.cold.byte_size(),'cold_summary_bytes':self.cold.summary_bytes(),'paused_full':int(self.paused_full),'blocked_seconds':self.blocked_seconds,'escrow_peak':self.escrow_peak,'max_session_new_items':self.bag_peak_session,'last_upgrade_ago_h':(at-self.last_upgrade)/3600 if self.last_upgrade is not None else -1,'comp_draws':self.draws['companion'],'pet_draws':self.draws['pet'],'owned_comp':len(self.owned),'owned_pet':len(self.pets),'pet_rank':self.pet_stars[self.pet],'focus_hits':self.focus_hits,'focus_guarantees':self.focus_hard,'focus_max_counter':self.focus_max_counter,'comp_target':self.targets['companion'],'pet_target':self.targets['pet'],'tokens_comp':b['companion_tokens'],'tokens_pet':b['pet_tokens'],'stone':b['stone'],'iron':b['iron'],'essence':b['essence'],'craft_ops':ops(craft),'enhance_ops':ops(enh),'reforge_ops':ops(wash),'craft_block_wait_s':wait(craft),'enhance_block_wait_s':wait(enh),'reforge_block_wait_s':wait(wash),'craft_stone_ratio':b['stone']/craft['stone'],'craft_iron_ratio':b['iron']/craft['iron'],'ledger_events':self.ledger.n,'ledger_hash':self.ledger.checksum,'battle_exact':self.battle_exact,'battle_sample':self.battle_sample,'battle_replay':self.battle_replay}
def run(seed,policy,horizon=90):
    s=Journey(seed,policy);rows=[]
    visits=s.opt['visits'];day=24*3600
    # first hour split four decisions, pure idle does not interact. At each subsequent session use <=8h.
    for i in range(4):s.farm(900,exact=True)
    rows.append(s.snapshot(3600))
    s.farm(7*3600,exact=seed%1000==1)
    rows.append(s.snapshot(28800))
    if visits==2:s.t=12*3600;s.farm(8*3600)
    s.t=day;rows.append(s.snapshot(day))
    for d in range(1,horizon):
        s.t=d*day;s.farm(8*3600)
        if visits==2:s.t=d*day+12*3600;s.farm(8*3600)
        s.t=(d+1)*day
        if d+1 in (7,30,90):rows.append(s.snapshot(s.t))
    s.check()
    first={'policy':policy,'seed':seed,**{k:v if v is not None else -1 for k,v in s.first_times.items()},'mean_upgrade_score_delta':avg(s.equip_delta),'upgrade_count':len(s.equip_delta),'bag_peak':s.bag_peak,'pity_comp':s.pity['companion'],'pity_pet':s.pity['pet']}
    ledger=[{'policy':policy,'seed':seed,'resource':k,'income':s.ledger.sources[k],'spent':s.ledger.sinks[k],'balance':s.ledger.bal[k]} for k in sorted(s.ledger.bal)]
    return rows,first,ledger,s
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--seeds',type=int,default=4);parser.add_argument('--days',type=int,default=90);parser.add_argument('--quick',action='store_true');parser.add_argument('--generic',action='store_true');parser.add_argument('--start-seed',type=int,default=11001);parser.add_argument('--variant',choices=['current','flow','depth','budget'],default='current');args=parser.parse_args()
    GENERIC=args.generic
    ACTIVE_CONFIG=json.loads(CANDIDATE_FILE.read_text()) if CANDIDATE_FILE.exists() else {}
    FLOW=args.variant in ('flow','depth','budget');DEPTH=args.variant in ('depth','budget');BUDGET=args.variant=='budget'
    if FLOW:E.update(FLOW_CFG['overrides'])
    if BUDGET:E.update(BUDGET_CFG['overrides'])
    suffix=('-'+args.variant if FLOW else '')+('-generic' if GENERIC else '')
    allrows=[];allfirst=[];allledger=[]
    start=time.monotonic()
    for policy,seed in itertools.product(MODELS,range(args.start_seed,args.start_seed+args.seeds)):
        rows,first,ledger,state=run(seed,policy,1 if args.quick else args.days)
        allrows+=rows;allfirst.append(first);allledger+=ledger
        print('completed',policy,seed,'floor',state.best,'items',state.drops,'elapsed',round(time.monotonic()-start,1),flush=True)
        csv_out('economy-paths'+suffix+'.csv',allrows);csv_out('economy-first'+suffix+'.csv',allfirst);csv_out('economy-ledger'+suffix+'.csv',allledger)
    summary=[]
    keys=[k for k in allrows[0] if k not in ('policy','seed','calendar_s','ledger_hash')]
    for policy,t in itertools.product(MODELS,sorted(set(x['calendar_s'] for x in allrows))):
        rs=[r for r in allrows if r['policy']==policy and r['calendar_s']==t]
        if not rs:continue
        row={'policy':policy,'calendar_s':t,'n':len(rs)}
        for k in keys:row[k+'_p50']=quant([r[k] for r in rs],.5);row[k+'_p90']=quant([r[k] for r in rs],.9)
        summary.append(row)
    csv_out('economy-summary'+suffix+'.csv',summary)
    print('DONE',len(allrows),len(allledger),round(time.monotonic()-start,2),flush=True)

"""Candidate v0.1 math research only. Stdlib. Does not import or alter production."""
from __future__ import annotations
import csv, itertools, json, math, random, statistics, pathlib, dataclasses, collections, heapq, hashlib
ROOT=pathlib.Path(__file__).parent
P=json.loads((ROOT/'parameters.json').read_text())
C=P['combat']; G=P['gear']; E=P['economy']; S=P['scaling']
CLASSES=list(P['classes'])
PET=('none','bird','turtle','fox','wood','fire')
ENEMIES=('melee','pack','tank','healer','burst','magic','poison_resist')
SEEDS=range(3001,3033)
DEV_SEEDS=range(101,109)
def clip(x,a,b):return min(b,max(a,x))
def relative(a,b):
    # dimensionless conversion from actor/gear level a into battle anchor b.
    if min(a,b)<1:raise ValueError('levels must be positive')
    d=S['log_linear']*(a-b)+S['log_curvature']*(math.log1p((a-1)/S['knee'])-math.log1p((b-1)/S['knee']))
    if d>30:return math.exp(30) # candidate early terminal dominance, NOT global scaling ceiling
    if d<-50:return 0.0
    return math.exp(d)
def log_scale(lv):return S['log_linear']*(lv-1)+S['log_curvature']*math.log1p((lv-1)/S['knee'])
def cap_rating(x,maximum):return maximum*max(0,x)/(C['rating_k']+max(0,x))
def quantile(xs,q):
    a=sorted(xs);return a[min(len(a)-1,max(0,math.ceil(q*len(a))-1))]
def summary(xs):
    return {'mean':round(statistics.mean(xs),4),'p10':quantile(xs,.1),'p50':quantile(xs,.5),'p90':quantile(xs,.9)}
def weighted(rng,weights):
    assert abs(sum(weights)-1)<1e-8
    t=rng.random()
    for i,p in enumerate(weights):
        t-=p
        if t<0:return i
    return len(weights)-1
def address_seed(seed,*names):
    return int.from_bytes(hashlib.sha256((':'.join(map(str,(seed,*names)))).encode()).digest()[:8],'little')
@dataclasses.dataclass(frozen=True)
class Gear:
    slot:int;quality:int;lv:int;enhance:int;ratings:dict;spent:float;total:float;effect:str|None
AFFIXES=[
 ('attack','crit','pen','haste'), ('hp','armor','resist','shield'),
 ('attack','hp','crit','resist'), ('hp','heal','armor','haste'),
 ('attack','dot','summon','crit'), ('attack','hp','pen','shield','heal','resist')]
def roll_gear(rng,lv,slot=None,boss=False,quality=None,enhance=0,prefer=None):
    slot=rng.randrange(6) if slot is None else slot
    quality=weighted(rng,G['boss_quality_weights'] if boss else G['quality_weights']) if quality is None else quality
    total=G['slot_budget'][slot]*G['quality_mult'][quality]
    normal=total*(1-G['mechanic_reserve'][quality])
    base=normal*.44
    basekey=('attack','armor','hp','hp','attack','resist')[slot]
    pool=AFFIXES[slot]
    keys=rng.sample(pool,min(len(pool),G['affix_count'][quality]))
    # Scale by raw budget split and quality/tier. 1..5 tier, 5 strongest.
    ratings={basekey:base}
    nominal=(normal-base)/len(keys)
    for key in keys:
        tier=weighted(rng,[.36,.29,.20,.11,.04])+1
        ratings[key]=ratings.get(key,0)+nominal*G['tier_fraction'][tier-1]*rng.uniform(.9,1)
    assert sum(ratings.values())<=normal+1e-9
    return Gear(slot,quality,lv,enhance,ratings,sum(ratings.values()),total,(prefer or rng.choice(CLASSES)) if quality>=3 else None)
def standard_kit(school,lv,kind='balanced',quality=1):
    # Same exact budget per slot; redistribute affix portion into plausible class preferences.
    preference={'sword':['attack','crit','haste','pen'],'thunder':['attack','haste','pen','crit'],'poison':['dot','attack','haste','resist'],'body':['hp','armor','shield','resist'],'summon':['summon','attack','haste','hp'],'medic':['heal','hp','haste','resist'],'array':['haste','attack','hp','pen']}[school]
    out=[]
    for slot,budget in enumerate(G['slot_budget']):
        total=budget*G['quality_mult'][quality];normal=total*(1-G['mechanic_reserve'][quality]);base=.44*normal
        basekey=('attack','armor','hp','hp','attack','resist')[slot];keys=AFFIXES[slot]
        priorit=next((k for k in preference if k in keys),keys[0]) if kind=='build' else keys[(slot+1)%len(keys)]
        if kind=='defense':
            defense=('hp','armor','resist','shield','heal')
            priorit=next((k for k in defense if k in keys),priorit)
        rt={basekey:base};rt[priorit]=rt.get(priorit,0)+.82*(normal-base)
        out.append(Gear(slot,quality,lv,0,rt,sum(rt.values()),total,school if quality>=3 else None))
    return out
@dataclasses.dataclass
class Unit:
    name:str;role:str;team:int;maxhp:float;atk:float;armor:float;resist:float;period:float;crit:float;critextra:float;pen:float;haste:float;healbonus:float;shieldbonus:float;dotbonus:float;summonbonus:float
    hp:float=0;shield:float=0;energy:float=0;action:float=0;actions:int=0;critcount:int=0;guard:int=0;vuln_until:int=0;buff_until:int=0;shock:int=0;poisons:list=dataclasses.field(default_factory=list);summons:list=dataclasses.field(default_factory=list);effect:bool=False;damage:float=0;healed:float=0;absorbed:float=0;received:float=0;procs:int=0
def hero(school,level,anchor,kit=None,power=1,delta=None,survival_floor=0):
    raw=P['classes'][school];ratio=relative(level,anchor)*power
    ratings=collections.Counter()
    for g in kit or []:
        fac=relative(g.lv,anchor)*(1+G['enhance_gain']*g.enhance)
        for k,v in g.ratings.items():ratings[k]+=v*fac
    if delta:ratings.update(delta)
    base_hp=max(raw['hp'],survival_floor); hp=base_hp*ratio+5*ratings['hp']
    # The same ordinary stat exchange: 5 HP per point versus 1.2 ATK per point.
    atk=(raw['atk']-(base_hp-raw['hp'])*1.2/5)*ratio+1.2*ratings['attack']
    assert atk>0
    u=Unit(school,school,0,hp,atk,raw['armor']*ratio+ratings['armor'],raw['resist']*ratio+ratings['resist'],raw['period'],
        C['crit_base']+cap_rating(ratings['crit'],C['crit_rate_cap']-C['crit_base']),C['crit_extra'],cap_rating(ratings['pen'],C['pen_cap']),cap_rating(ratings['haste'],C['haste_cap']),
        cap_rating(ratings['heal'],.9),cap_rating(ratings['shield'],1),cap_rating(ratings['dot'],1.1),cap_rating(ratings['summon'],1.1))
    u.hp=hp;u.effect=any(g.effect==school for g in kit or []);return u
# Enemy base parameters (arbitrary candidates, not fitted) measured at anchor floor.
ENEMY_TABLE={
 'melee':[(470,28,12,8,1.65)], 'pack':[(185,13,8,8,1.8)]*3,
 'tank':[(600,24,43,11,1.9)], 'healer':[(470,25,12,8,1.75),(170,9,7,7,2.0)],
 'burst':[(570,49,12,15,2.8)], 'magic':[(500,30,8,47,1.65)],
 'poison_resist':[(555,28,11,23,1.7)]
}
def enemies(kind,difficulty,curve='uniform',hp_scale=None,atk_scale=None,res_scale=None):
    scale=difficulty
    out=[]
    for i,(hp,a,arm,res,period) in enumerate(ENEMY_TABLE[kind]):
        role='healer' if kind=='healer' and i==1 else kind
        hp*=scale if hp_scale is None else hp_scale
        other=math.sqrt(scale) if curve=='split' else scale
        att=other if atk_scale is None else atk_scale
        defense=other if res_scale is None else res_scale
        u=Unit(kind+str(i),role,1,hp,a*att,arm*defense,res*defense,period,.06,.5,0,0,0,0,0,0);u.hp=hp;out.append(u)
    return out
def alive(units):return [u for u in units if u.hp>1e-8]
def low(units):return min(units,key=lambda u:u.hp/u.maxhp)
def pick_enemy(units,policy):
    if policy=='synergy':
        return min(units,key=lambda u:(u.role!='healer',u.hp/u.maxhp))
    return units[0]
def mitigate(rating,pen,max_mit):
    r=max(0,rating)*(1-clip(pen,0,C['pen_cap']))
    return min(max_mit,r/(r+C['armor_k']))
def calc_damage(a,b,coeff,kind,rand,tick,allow_crit=True):
    crit=allow_crit and rand.random()<a.crit
    mit=mitigate(b.armor if kind=='physical' else b.resist,a.pen,C['mitigation_max'] if kind=='physical' else C['resist_max'])
    if kind=='dot' and b.role=='poison_resist':mit=min(.85,mit+.35)
    mult=(1+.15*(tick<b.vuln_until))*(1+.13*(tick<a.buff_until));mult=min(1.6,mult)
    x=a.atk*coeff*(1+rand.uniform(-C['variance'],C['variance']))*(1+(a.critextra if crit else 0))*(1-mit)*mult
    return max(0,x),crit
def hurt(a,b,damage):
    assert math.isfinite(damage) and damage>=0
    actual_shield=min(b.shield,damage);b.shield-=actual_shield
    taken=min(b.hp,max(0,damage-actual_shield));b.hp-=taken
    a.damage+=taken+actual_shield;b.received+=taken;b.absorbed+=actual_shield
    return taken
def protect(u,amt):u.shield=min(u.maxhp*C['shield_cap_hp'],u.shield+max(0,amt))
def heal(a,b,amount,overflow=False):
    effective=min(max(0,amount),b.maxhp-b.hp);b.hp+=effective;a.healed+=effective
    if overflow:protect(b,(amount-effective)*.25)
def battle(team,kind,seed,pet='none',anchor=30,actor_lv=None,power=1.0,difficulty=1.,build='build',ablate=None,delta=None,rules='synergy',quality=1,variant='none',curve='uniform',kits=None,survival_floor=0,guard_policy=False,enemy_hp=None,enemy_atk=None,enemy_res=None):
    assert len(team)==3 and len(set(team))==3
    rng=random.Random(seed)
    lv=anchor if actor_lv is None else actor_lv
    party=[hero(x,lv,anchor,(kits[x] if kits else standard_kit(x,lv,build,quality)),power,delta,survival_floor) for x in team]
    foes=enemies(kind,difficulty,curve,enemy_hp,enemy_atk,enemy_res)
    pet_source=dataclasses.replace(party[0],name=pet,role='pet',atk=14*relative(lv,anchor),damage=0.,healed=0.)
    tick_s=C['tick_s'];ticks=int(C['timeout_s']/tick_s)
    proc_max=events_max=0;reason='timeout'
    for tick in range(1,ticks+1):
        if not alive(foes):reason='win';break
        if not alive(party):reason='dead';break
        events=0
        if variant=='cleanse' and tick%16==0:
            for b in foes:b.poisons=[];b.shock=0
        # Root DOTs; all on tick boundary; poison snapshot belongs to source and expiry.
        for b in alive(foes):b.poisons=[p for p in b.poisons if p[2]>=tick]
        if tick%4==0:
            for b in alive(foes):
                for a,amt,exp in b.poisons:
                    hurt(a,b,amt);events+=1
        for a in alive(party):
            # Summons do not generate new summons or trigger attack procs.
            a.summons=[p for p in a.summons if p[1]>=tick]
            if tick%8==0:
                for amt,expiry in a.summons:
                    e=alive(foes)
                    if e:hurt(a,e[0],amt);events+=1
        for a in party+foes:
            if a.hp<=1e-8:continue
            opponents=alive(foes if a.team==0 else party)
            if not opponents:break
            a.action+=tick_s*(1+a.haste)
            if a.action+1e-9<a.period:continue
            a.action-=a.period
            a.actions+=1;budget=C['proc_budget_per_root'];used=0
            if a.team==1:
                if a.role=='healer' and a.actions%2==0:
                    t=low(alive(foes));heal(a,t,a.atk*4.2);events+=1;continue
                target=next((u for u in opponents if u.role=='body' and u.guard>=tick),opponents[0])
                if variant=='flank' and a.actions%3==0:target=opponents[-1]
                if variant=='spread':target=opponents[(a.actions-1)%len(opponents)]
                coef=(1.65 if a.role=='burst' and a.actions%3==0 else 1)
                damage,_=calc_damage(a,target,coef,'magic' if a.role=='magic' else 'physical',rng,tick)
                hurt(a,target,damage);events+=1
                if target.role=='body' and ablate!='body' and target.hp>0 and used<budget:
                    d,_=calc_damage(target,a,.23,'physical',rng,tick,False);hurt(target,a,d);target.procs+=1;used+=1;events+=1
            else:
                target=pick_enemy(opponents,rules)
                def attack(b,coeff,typ='physical',allow=True):
                    nonlocal events
                    d,crit=calc_damage(a,b,coeff,typ,rng,tick,allow);hurt(a,b,d);events+=1;return crit
                if guard_policy and a.hp/a.maxhp<.38 and a.actions%3==0:
                    # replaces an entire attack, not a free passive. Bounded shield and small recovery.
                    heal(a,a,a.maxhp*.08);protect(a,a.maxhp*.12*(1+a.shieldbonus));events+=1;continue
                if a.role=='sword':
                    crit=attack(target,1.08);target.vuln_until=tick+12
                    if crit:a.critcount+=1
                    if a.critcount>=2 and target.hp>0 and ablate!='sword' and used<budget:
                        a.critcount=0;attack(target,.86 if a.effect else .68,allow=False);used+=1
                elif a.role=='thunder':
                    if a.actions%3==0 and ablate!='thunder':
                        for t in opponents[:3]:
                            if used>=budget:break
                            shock=t.shock;t.shock=0
                            # Consume accumulated mark, and poison only if present; limited to 3 consumed stacks.
                            stacks=min(3,len(t.poisons));t.poisons=t.poisons[stacks:]
                            attack(t,.8+.40*shock+.16*stacks,'magic',False);used+=1
                    else:attack(target,.94,'magic');target.shock=min(3,target.shock+1)
                elif a.role=='poison':
                    attack(target,.45,'magic')
                    if ablate!='poison':
                        if len(target.poisons)<C['dot_stacks_max']:
                            amount=a.atk*.22*(1+a.dotbonus)*(1-mitigate(target.resist, a.pen,C['resist_max']))*(.55 if target.role=='poison_resist' else 1)
                            target.poisons.append((a,amount,tick+20));used+=1
                        elif a.actions%4==0:
                            attack(target,.85,'magic',False);used+=1
                elif a.role=='body':
                    attack(target,.8);protect(a,a.maxhp*.10*(1+a.shieldbonus));a.guard=tick+12
                elif a.role=='summon':
                    attack(target,.62,'magic')
                    if a.actions%2==0 and len(a.summons)<C['summon_max'] and ablate!='summon':
                        a.summons.append((a.atk*.62*(1+a.summonbonus),tick+28));used+=1
                elif a.role=='medic':
                    t=low(alive(party))
                    if t.hp<t.maxhp*.8 and ablate!='medic':
                        heal(a,t,a.atk*2.15*(1+a.healbonus)*(.50 if variant=='heal_cut' else 1),True);used+=1;events+=1
                    else:attack(target,.78,'magic')
                elif a.role=='array':
                    attack(target,.72,'magic')
                    if a.actions%3==0 and ablate!='array':
                        for t in alive(party):t.buff_until=tick+16
                        target.vuln_until=tick+16;used+=1
                a.procs+=used
            proc_max=max(proc_max,used)
        # independent pet root, at most one action per 4sec and no recursive procs
        if pet!='none' and tick%16==0 and alive(party) and alive(foes):
            u=pet_source;e=alive(foes)[0]
            if pet=='bird':hurt(u,e,u.atk*(.7 if e.shock else .35))
            elif pet=='turtle':t=low(alive(party));protect(t,t.maxhp*.09)
            elif pet=='fox':e.vuln_until=tick+14
            elif pet=='wood':heal(u,low(alive(party)),u.atk*.6)
            elif pet=='fire':
                stacks=min(2,len(e.poisons));e.poisons=e.poisons[stacks:];hurt(u,e,u.atk*(.34+.17*stacks))
            events+=1
        events_max=max(events_max,events)
        assert events<=C['global_tick_event_cap'] and proc_max<=C['proc_budget_per_root']
        for u in party+foes:
            assert -1e-8<=u.hp<=u.maxhp+1e-8 and -1e-8<=u.shield<=u.maxhp*C['shield_cap_hp']+1e-8
            assert math.isfinite(u.hp) and len(u.poisons)<=C['dot_stacks_max'] and len(u.summons)<=C['summon_max']
        if not alive(foes):reason='win';break
        if not alive(party):reason='dead';break
    return {'win':int(reason=='win'),'duration':tick*tick_s,'reason':reason,'enemy_hp_pct':sum(u.hp for u in foes)/sum(u.maxhp for u in foes),'team_hp_pct':sum(u.hp for u in party)/sum(u.maxhp for u in party),
        'damage':sum(u.damage for u in party),'healing':sum(u.healed for u in party),'pet_damage':pet_source.damage,'pet_healing':pet_source.healed,'procs':sum(u.procs for u in party),'events_max':events_max,'proc_max':proc_max}
def write_csv(name,rows):
    if not rows:return
    with (ROOT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def calibration():
    teams=[('sword','body','medic'),('thunder','poison','medic'),('summon','array','body'),('sword','thunder','array')]
    rows=[]; chosen={}
    for kind in ENEMIES:
        scores=[]
        for d in [1.0,1.5,1.75,2.,2.25,2.5,2.75,3.,3.25,3.5,3.75,4.,4.5,5.]:
            wins=statistics.mean(battle(team,kind,seed,difficulty=d)['win'] for team in teams for seed in DEV_SEEDS)
            rows.append({'enemy':kind,'difficulty':d,'dev_win_rate':wins,'target_win_rate':.60})
            scores.append((abs(wins-.60),d))
        chosen[kind]=min(scores)[1]
    write_csv('combat-calibration-dev.csv',rows)
    return chosen
def run_combat():
    rows=[]; raw=[]; diff=calibration()
    (ROOT/'calibrated-difficulty.json').write_text(json.dumps(diff,indent=2))
    # All 35 distinct triple combinations, 7 enemy shapes, two gear policies, 16 held-out/fixed seeds; uniform no pet.
    for team,kind,build in itertools.product(itertools.combinations(CLASSES,3),ENEMIES,('balanced','build')):
        rs=[battle(team,kind,s,build=build,difficulty=diff[kind]) for s in SEEDS]
        for s,r in zip(SEEDS,rs):raw.append({'team':'+'.join(team),'enemy':kind,'gear':build,'difficulty':diff[kind],'seed':s,**r})
        rows.append({'team':'+'.join(team),'enemy':kind,'gear':build,'difficulty':diff[kind],'win_rate':round(statistics.mean(r['win'] for r in rs),4),'duration_p50':quantile([r['duration'] for r in rs],.5),'enemy_hp_pct_mean':round(statistics.mean(r['enemy_hp_pct'] for r in rs),4),'damage_mean':round(statistics.mean(r['damage'] for r in rs),3),'healing_mean':round(statistics.mean(r['healing'] for r in rs),3),'max_events':max(r['events_max'] for r in rs),'max_procs':max(r['proc_max'] for r in rs)})
    write_csv('combat-matrix.csv',rows);write_csv('combat-raw.csv',raw)
    # Sensitivity: 4 archetypes x 7 enemy types x 8 paired RNG x attack ratio. Also pet selection.
    sample=[('sword','body','medic'),('thunder','poison','medic'),('summon','array','body'),('sword','thunder','array')]
    sensitivity=[]
    for team,kind,power in itertools.product(sample,ENEMIES,[.9,1.,1.1]):
        rs=[battle(team,kind,s,power=power,difficulty=diff[kind]) for s in SEEDS[:8]]
        sensitivity.append({'team':'+'.join(team),'enemy':kind,'base_stat_scale':power,'win_rate':statistics.mean(r['win'] for r in rs),'duration_mean':round(statistics.mean(r['duration'] for r in rs),3),'enemy_hp_mean':round(statistics.mean(r['enemy_hp_pct'] for r in rs),4)})
    write_csv('combat-sensitivity.csv',sensitivity)
    pets=[]
    for team,kind,pet in itertools.product(sample,ENEMIES,PET):
        rs=[battle(team,kind,s,pet=pet,difficulty=diff[kind]) for s in SEEDS[:8]]
        pets.append({'team':'+'.join(team),'enemy':kind,'pet':pet,'win_rate':statistics.mean(r['win'] for r in rs),'duration_mean':round(statistics.mean(r['duration'] for r in rs),3),'enemy_hp_mean':round(statistics.mean(r['enemy_hp_pct'] for r in rs),4),'pet_damage_mean':round(statistics.mean(r['pet_damage'] for r in rs),4),'pet_healing_mean':round(statistics.mean(r['pet_healing'] for r in rs),4)})
    write_csv('pet-matrix.csv',pets)
    # At matched level this same normalized fight is invariant, including level 1M.
    anchor_tests=[]
    team=sample[0]
    for lv in [1,30,1000,1000000]:
        r=battle(team,'tank',42,anchor=lv)
        assert r['win']==battle(team,'tank',42,anchor=1)['win']
        assert r['duration']==battle(team,'tank',42,anchor=1)['duration']
        assert math.isfinite(log_scale(lv))
        anchor_tests.append({'floor':lv,'display_log10_scale':log_scale(lv)/math.log(10),**r})
    write_csv('high-floor.csv',anchor_tests)
    rates=[r['win_rate'] for r in rows if r['gear']=='build']
    top=collections.defaultdict(list)
    for r in rows:
        if r['gear']=='build':top[r['team']].append(r['win_rate'])
    return {'difficulty_fitted_from_dev_seeds':diff,'dev_seed_count':len(DEV_SEEDS),'holdout_seed_count':len(SEEDS),'battles_main':len(raw),'battles_sensitivity':len(sensitivity)*8,'battles_pets':len(pets)*8,'win_rate_mean':statistics.mean(rates),'cell_all_win':sum(x==1 for x in rates),'cell_all_lose':sum(x==0 for x in rates),'team_mean_min':min(statistics.mean(v) for v in top.values()),'team_mean_max':max(statistics.mean(v) for v in top.values()),'max_tick_events':max(r['max_events'] for r in rows),'max_root_procs':max(r['max_procs'] for r in rows)}
def run_transfer():
    diff=json.loads((ROOT/'calibrated-difficulty.json').read_text())
    dev={tuple(sorted(t)) for t in [('sword','body','medic'),('thunder','poison','medic'),('summon','array','body'),('sword','thunder','array')]}
    held=[t for t in itertools.combinations(CLASSES,3) if tuple(sorted(t)) not in dev]
    rows=[]
    for team,kind,variant,curve in itertools.product(held,['pack','burst','healer','poison_resist'],['none','flank','spread','cleanse','heal_cut'],['uniform','split']):
        rs=[battle(team,kind,s,difficulty=diff[kind],variant=variant,curve=curve) for s in range(5001,5009)]
        rows.append({'team':'+'.join(team),'enemy':kind,'variant':variant,'curve':curve,'win_rate':statistics.mean(r['win'] for r in rs),'time_mean':round(statistics.mean(r['duration'] for r in rs),3),'remaining_enemy_hp_mean':round(statistics.mean(r['enemy_hp_pct'] for r in rs),4)})
    write_csv('transfer-matrix.csv',rows)
    # Paired gear replacement: same class, level, quality and one slot improved.
    upgrades=[]
    for team,kind,s in itertools.product(held,['tank','pack','burst'],range(6001,6009)):
        rng=random.Random(address_seed(s,*team,kind));kits={x:[roll_gear(rng,30,slot=j,quality=1) for j in range(6)] for x in team}
        x=team[0];before=battle(team,kind,s,difficulty=diff[kind],kits=kits)
        # deterministic upgrade within same rarity+affixes, formula preserves budget ratios; compare an enhanced weapon.
        kit2={k:list(v) for k,v in kits.items()};kit2[x][0]=dataclasses.replace(kit2[x][0],enhance=4)
        after=battle(team,kind,s,difficulty=diff[kind],kits=kit2)
        upgrades.append({'team':'+'.join(team),'enemy':kind,'seed':s,'win_before':before['win'],'win_after':after['win'],'duration_before':before['duration'],'duration_after':after['duration'],'remaining_enemy_hp_before':before['enemy_hp_pct'],'remaining_enemy_hp_after':after['enemy_hp_pct']})
    write_csv('upgrade-paired.csv',upgrades)
    agg=[]
    for v,curve in itertools.product(['none','flank','spread','cleanse','heal_cut'],['uniform','split']):
        rs=[r for r in rows if r['variant']==v and r['curve']==curve]
        agg.append({'variant':v,'curve':curve,'win_rate':statistics.mean(r['win_rate'] for r in rs),'all_win_cells':sum(r['win_rate']==1 for r in rs),'all_lose_cells':sum(r['win_rate']==0 for r in rs),'cells':len(rs)})
    write_csv('transfer-summary.csv',agg)
    return {'held_out_teams':len(held),'held_out_seeds':8,'battles':len(rows)*8,'paired_upgrade_trials':len(upgrades),'upgrade_win_delta':statistics.mean(r['win_after']-r['win_before'] for r in upgrades),'upgrade_enemy_hp_delta':statistics.mean(r['remaining_enemy_hp_after']-r['remaining_enemy_hp_before'] for r in upgrades)}
def pity_schedule(conf):
    # counter f = number of previous consecutive non-rare outcomes, hard = number of pulls including success
    return [1.0 if f==conf['hard']-1 else min(1.,conf['base']+max(0,f-conf['soft_start']+1)*conf['slope']) for f in range(conf['hard'])]
def pmf_first(schedule):
    mass=[];survive=1.
    for p in schedule:
        mass.append(survive*p);survive*=1-p
    assert abs(sum(mass)-1)<1e-10
    return [0.]+mass
def convolution(a,b):
    out=[0.]*(len(a)+len(b)-1)
    for i,p in enumerate(a):
        for j,q in enumerate(b):out[i+j]+=p*q
    return out
def pmf_stats(pmf):
    assert abs(sum(pmf)-1)<1e-8
    cdf=[];total=0.
    for p in pmf:total+=p;cdf.append(total)
    return {'mean':sum(i*p for i,p in enumerate(pmf)),**{f'p{int(q*100)}':next(i for i,c in enumerate(cdf) if c+1e-12>=q) for q in (.5,.9,.95,.99)},'max':max(i for i,p in enumerate(pmf) if p>0)}
def probability():
    out=[]
    for pool,conf in P['gacha'].items():
        for scenario,base in [('base_minus_25%',conf['base']*.75),('candidate',conf['base']),('base_plus_25%',conf['base']*1.25)]:
            sc=pity_schedule({**conf,'base':base});p=pmf_first(sc)
            two=convolution(p,p);featured=conf['featured'];target=[(p[i] if i<len(p) else 0)*featured+(1-featured)*two[i] for i in range(len(two))]
            for label,dist in [('any_high',p),('featured',target)]:
                stats=pmf_stats(dist)
                rng=random.Random(6552)
                data=[]
                for _ in range(20000):
                    stages=1+(label=='featured' and rng.random()>featured)
                    pulls=0
                    for _ in range(stages):
                        for h in sc:
                            pulls+=1
                            if rng.random()<h:break
                    data.append(pulls)
                mc=statistics.mean(data);se=statistics.stdev(data)/math.sqrt(len(data));assert abs(mc-stats['mean'])<5*se+1e-7
                out.append({'pool':pool,'scenario':scenario,'target':label,**{k:round(v,4) for k,v in stats.items()},'mean_days_at_fixed_income':round(stats['mean']/conf['daily_income'],4),'p90_days_at_fixed_income':round(stats['p90']/conf['daily_income'],4),'mc_mean':round(mc,4),'mc_samples':len(data)})
    write_csv('pity-exact.csv',out)
    dup=[]
    for pool,conf in P['gacha'].items():
        p=pmf_first(pity_schedule(conf));two=convolution(p,p);f=conf['featured'];dist=[(p[i] if i<len(p) else 0)*f+(1-f)*two[i] for i in range(len(two))]
        cumul=[1.]
        for count in (1,2,3,4):
            cumul=convolution(cumul,dist);q=pmf_stats(cumul)
            dup.append({'pool':pool,'target_copies_from_zero':count,**q,'p90_days_at_fixed_income':q['p90']/conf['daily_income']})
    write_csv('pity-multiple-target.csv',dup)
    return out
def gear_test():
    rng=random.Random(1812);counter=collections.Counter();quality_stats=collections.defaultdict(list);target=0;tierup=0
    for _ in range(20000):
        item=roll_gear(rng,30)
        counter[item.quality]+=1;quality_stats[item.quality].append(item.spent/item.total)
        target+=int(item.slot==0 and item.quality>=3 and item.effect=='sword')
        # No duplicate affix keys in roll: dictionary aggregated base and affixes.
        assert item.spent<=item.total*(1-G['mechanic_reserve'][item.quality])+1e-8
        assert item.lv==30 and item.slot in range(6)
    # For base target one must roll legendary/mythic, weapon slot and correct school independently.
    rate=(sum(G['quality_weights'][3:])/6)/len(CLASSES)
    # Each battle drops with p .62; example 20-second duration plus 3-second rest and success .85.
    trial_rate=3600/23*.85*G['drop_probability']
    expected=1/rate
    q90=math.ceil(math.log(.1)/math.log1p(-rate));q50=math.ceil(math.log(.5)/math.log1p(-rate))
    rows=[{'quality':q,'counts':counter[q],'freq':counter[q]/20000,'weight':G['quality_weights'][q],'avg_budget_used':statistics.mean(quality_stats[q])} for q in range(5)]
    write_csv('gear-quality.csv',rows)
    # P90 for a target item: compare uniform to targeted school+slot interventions, not claims of playtest.
    formulas=[]
    for label,slot_rate,school_rate in [('uniform',1/6,1/7),('targeted',.45,.65)]:
        for drop in [.48,.62,.76]:
            p=sum(G['quality_weights'][3:])*slot_rate*school_rate
            items=(1/p, math.ceil(math.log(.5)/math.log1p(-p)),math.ceil(math.log(.1)/math.log1p(-p)))
            rate_items=3600/23*.85*drop
            formulas.append({'strategy':label,'drop_probability':drop,'target_conditional_item_probability':p,'items_mean':items[0],'items_p50':items[1],'items_p90':items[2],'hours_mean_example':items[0]/rate_items,'hours_p50_example':items[1]/rate_items,'hours_p90_example':items[2]/rate_items})
    write_csv('gear-target-time.csv',formulas)
    return {'samples':20000,'target_count':target,'target_probability_exact':rate,'target_probability_empirical':target/20000,'drop_items_h_assumption':trial_rate,'target_items_mean':expected,'target_items_p50':q50,'target_items_p90':q90}
def economy_surrogate(suffix=''):
    # Ledger model, NOT combat proof: fixed win/duration calibrated from one actual bench cell; hourly batch; replenishes bag via salvage.
    # 2 sessions/day cap 8 h each vs 1 or 3, 10+ seeds, 30 days
    # Character progression level budget separate from floor progression. Floor unlock proxy from gear/character levels.
    # Rewards/mastery scaled with floor; costs with assigned upgrade level.
    cohorts=[];first=[]
    for sessions in [1,2,3]:
        for policy in ['no_craft','craft','craft_enhance']:
            for seed in range(4001,4021):
                rng=random.Random(address_seed(seed,sessions,policy));st=E['initial_stone'];iron=E['initial_iron'];ess=E['initial_essence']
                xp=0;lv=1;highest=0;gear_lv=1;enh=0;draw_c=draw_p=0;wins=0;drop_count=0;crafts=0;last_gain=0;slots=[0]*6
                stages=[1,8,24,168,720]
                total_time=0;first_target=None;ledger_in=[st,iron,ess];ledger_out=[0,0,0]
                for hour in range(1,721):
                    # staggered one-hour batches within offline cap. Sessions equally spaced every day
                    if (hour-1)%24 >= min(24,sessions*E['offline_cap_h']):
                        if hour in stages:
                            cohorts.append({'sessions_day':sessions,'policy':policy,'seed':seed,'calendar_hours':hour,'active_hours':total_time,'lv':lv,'floor_proxy':highest,'stone':st,'iron':iron,'essence':ess,'enh':enh,'wins':wins,'drops':drop_count,'crafts':crafts,'gacha_c_tokens':draw_c,'gacha_p_tokens':draw_p})
                        continue
                    total_time+=1
                    # Determine controllable progression proxy from level and gear, then sample win & duration from empirically measured normalized combat.
                    floor=max(1,highest+1)
                    # Known limitation: heuristic proxy, not tied to production combat. Normalize to relative power; each hour 3 bench fights.
                    # Sample 3 actual candidate battles for this floor-power combination; derive renewal rate.
                    power=clip(relative(lv,floor)**.55 * relative(gear_lv,floor)**.25*(1+enh*.012),.55,1.45)
                    # No per-hour expensive combat; lookup piecewise linear bench based on candidate power, precomputed below.
                    w,sec=lookup_rate(power)
                    attempts=max(1,int(3600/(sec+C['rest_s'])))
                    # binomial exact without external packages; capped batch size by duration bound.
                    nwin=sum(rng.random()<w for _ in range(attempts));wins+=nwin
                    # Push through limited number of newly cleared floors per hour if viable; stockpile otherwise.
                    if w>=.60 and nwin>0:
                        new=min(lv+max(1,gear_lv//6),highest+max(1,min(nwin,4)))
                        if new>highest:
                            diff=new-highest
                            delta_st=diff*E['first_clear_stone'];st+=delta_st;ledger_in[0]+=delta_st
                            draw_c+=new//5-highest//5;draw_p+=new//10-highest//10
                            highest=new
                    farm_floor=max(1,highest)
                    # Quantity scale lower than cost slope; simulate only reachable proxy levels.
                    reward=(1+farm_floor/100)**E['normalized_reward_exponent']
                    g_st=round(nwin*E['stone_per_win']*reward);g_ir=round(nwin*E['iron_per_win']*reward);g_es=nwin*E['essence_per_win']
                    st+=g_st;iron+=g_ir;ess+=g_es;ledger_in[0]+=g_st;ledger_in[1]+=g_ir;ledger_in[2]+=g_es
                    xp+=nwin*E['xp_per_win']
                    while xp>=E['normalized_xp_base']+E['normalized_xp_linear']*(lv-1):
                        xp-=E['normalized_xp_base']+E['normalized_xp_linear']*(lv-1);lv+=1
                    # Actual item pool sampling with area hint and salvage yield; simplified one personal inventory (six slots) only.
                    nd=sum(rng.random()<G['drop_probability'] for _ in range(nwin));drop_count+=nd
                    for _ in range(nd):
                        q=weighted(rng,G['quality_weights']);slot=rng.randrange(6);school=rng.randrange(7)
                        if first_target is None and q>=3 and slot==0 and school==0:first_target=total_time
                        if farm_floor+q*3>slots[slot]:slots[slot]=farm_floor+q*3
                        else:
                            ir=G['salvage_iron'][q];es=G['salvage_essence'][q];iron+=ir;ess+=es;ledger_in[1]+=ir;ledger_in[2]+=es
                    gear_lv=max(1,round(statistics.mean(slots)))
                    # Craft and enhance as voluntary deterministic competing drains, exponential cost tied to floor/level.
                    if policy!='no_craft':
                        cost_scale=(1+farm_floor/100)**E['normalized_cost_exponent']
                        cst=round(E['normalized_craft_stone']*cost_scale);cir=round(E['normalized_craft_iron']*cost_scale)
                        # One craft per active hour, cannot profit from salvage (even highest rarity outputs).
                        for batch in range(E['normalized_craft_limit_per_h']):
                            if not(st>=cst and iron>=cir):break
                            st-=cst;iron-=cir;ledger_out[0]+=cst;ledger_out[1]+=cir;crafts+=1
                            idx=slots.index(min(slots));slots[idx]=max(slots[idx],farm_floor+weighted(rng,G['quality_weights'])*3)
                        if policy=='craft_enhance':
                            cost=math.ceil(E['enhance_cost_base']*E['enhance_cost_growth']**enh)
                            if ess>=cost:ess-=cost;ledger_out[2]+=cost;enh+=1;last_gain=hour
                    # Daily tokens only from capped simulated session rewards, never purchases or fake daily costs.
                    if (hour-1)%24==0:
                        draw_c+=P['gacha']['companion']['daily_income'];draw_p+=P['gacha']['pet']['daily_income']
                    assert st>=0 and iron>=0 and ess>=0
                    assert [st,iron,ess]==[i-o for i,o in zip(ledger_in,ledger_out)]
                    if hour in stages:
                        cohorts.append({'sessions_day':sessions,'policy':policy,'seed':seed,'calendar_hours':hour,'active_hours':total_time,'lv':lv,'floor_proxy':highest,'stone':st,'iron':iron,'essence':ess,'enh':enh,'wins':wins,'drops':drop_count,'crafts':crafts,'gacha_c_tokens':draw_c,'gacha_p_tokens':draw_p})
                first.append({'sessions_day':sessions,'policy':policy,'seed':seed,'first_target_active_hour':first_target if first_target is not None else -1,'enh_last_gain_hour':last_gain,'all_balances_nonnegative':True})
    write_csv('economy-cohorts'+suffix+'.csv',cohorts);write_csv('economy-first-target'+suffix+'.csv',first)
    summary_rows=[]
    for group in itertools.product([1,2,3],['no_craft','craft','craft_enhance'],stages):
        selected=[r for r in cohorts if (r['sessions_day'],r['policy'],r['calendar_hours'])==group]
        row={'sessions_day':group[0],'policy':group[1],'calendar_hours':group[2]}
        for col in ['lv','floor_proxy','stone','iron','essence','enh','wins','drops','crafts','gacha_c_tokens','gacha_p_tokens']:
            row[col+'_p50']=quantile([r[col] for r in selected],.5)
        summary_rows.append(row)
    write_csv('economy-summary'+suffix+'.csv',summary_rows)
    return {'cohorts':180,'snapshots':len(cohorts),'all_ledger_checks_pass':True}
# Bench actual normalized battles for macro sensitivity, fixed before macro.
def init_lookup():
    global LOOKUP
    LOOKUP=[]
    for i in range(10):
        power=.55+.1*i
        rs=[battle(('sword','body','medic'),kind,seed,power=power,difficulty=E['farm_bench_difficulty']) for kind in ('melee','tank','healer','burst','pack') for seed in range(71,79)]
        LOOKUP.append((power,statistics.mean(r['win'] for r in rs),statistics.mean(r['duration'] for r in rs)))
    write_csv('economy-renewal-bench.csv',[{'relative_power':p,'win_rate':w,'duration_mean_s':s} for p,w,s in LOOKUP])
def lookup_rate(power):
    p,w,s=min(LOOKUP,key=lambda x:abs(x[0]-power))
    return w,s
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--section',choices=['all','combat','probability','economy','transfer'],default='all');a=parser.parse_args()
    results={}
    if a.section in ('all','probability'):results['pity']=probability();results['gear']=gear_test()
    if a.section in ('all','combat'):results['combat']=run_combat()
    if a.section in ('all','economy'):init_lookup();results['economy']=economy_surrogate()
    if a.section in ('all','transfer'):results['transfer']=run_transfer()
    name='results.json' if a.section=='all' else f'results-{a.section}.json'
    (ROOT/name).write_text(json.dumps(results,indent=2,ensure_ascii=False))
    print(json.dumps(results,indent=2,ensure_ascii=False))

"""r3 isolated candidate: shared item generation, economy stat construction, and deterministic combat. No production imports."""
from __future__ import annotations
from dataclasses import dataclass,field,replace,asdict
import pathlib,json,math,random,statistics,itertools,csv,hashlib,collections
R=pathlib.Path(__file__).parent
P=json.loads((R/'parameters.json').read_text()); G=P['gear'];E=P['economy'];B=P['battle'];S=P['scale']
ROLES=tuple(P['classes']);PET=('none','bird','turtle','fox','wood','fire')
REGIONS=('sword','body','thunder','poison','summon','medic','array')
SLOTS=('weapon','armor','helm','jade','orb','talisman')
AFFIXES=(('attack','crit','haste','pen'),('hp','armor','res','shield'),('attack','hp','crit','res'),('hp','heal','armor','haste'),('attack','dot','summon','crit'),('attack','hp','pen','shield','heal','res'))
BASE_KEYS=('attack','armor','hp','hp','attack','res')
PREF={'sword':('attack','crit','haste','pen'),'thunder':('attack','haste','pen','crit'),'poison':('dot','attack','haste','res'),'body':('hp','armor','shield','res'),'summon':('summon','attack','haste','hp'),'medic':('heal','hp','haste','res'),'array':('haste','attack','hp','pen')}
DEF=('hp','armor','res','shield','heal')
def clip(x,a,b):return max(a,min(x,b))
def address(*x):return int.from_bytes(hashlib.blake2b(':'.join(map(str,x)).encode(),digest_size=8).digest(),'little')
def avg(x):return statistics.mean(x) if x else 0
def quant(x,p):return sorted(x)[max(0,min(len(x)-1,math.ceil(len(x)*p)-1))] if x else None
def choose(rng,prob):
    assert abs(sum(prob)-1)<1e-7
    u=rng.random()
    for i,p in enumerate(prob):
        u-=p
        if u<0:return i
    return len(prob)-1
def logscale(lv):return S['a']*(lv-1)+S['b']*math.log1p((lv-1)/S['k'])
def rel(x,y):
    assert min(x,y)>=1
    delta=S['a']*(x-y)+S['b']*math.log((S['k']+x-1)/(S['k']+y-1))
    # Only test finite normalized range. Explicitly reject extreme comparisons; no silent saturation.
    if not -45<=delta<=45:raise ValueError('level gap requires log-domain dominance or exact extended representation')
    return math.exp(delta)
def csv_out(name,rows):
    if not rows:return
    with (R/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
@dataclass(frozen=True)
class Affix:
    key:str;tier:int;points:float
@dataclass(frozen=True)
class Item:
    uid:int;slot:int;lv:int;q:int;base:float;affix:tuple[Affix,...];enh:int=0;effect:str|None=None;setid:str|None=None;lockindex:int=-1
    def budget(self):return G['budget_by_slot'][self.slot]*G['quality_mult'][self.q]
    def total(self):return self.base+sum(a.points for a in self.affix)
    def normalbudget(self):return self.budget()*(1-G['mechanic_reserve'][self.q])
    def check(self):
        assert self.lv>=1 and self.enh>=0 and 0<=self.slot<6 and 0<=self.q<5
        assert self.total()<=self.normalbudget()+1e-7 and self.base>=0
        assert len(set(a.key for a in self.affix))==len(self.affix)
        assert all(1<=a.tier<=5 and a.key in AFFIXES[self.slot] and a.points>=0 for a in self.affix)
def roll_item(rng,uid,lv,slot=None,region=None,boss=False,quality=None,starter=False,stress=False,depth_bonus=False,mechanic_pool=None):
    slot=rng.randrange(6) if slot is None else slot
    probs=list(G['boss_quality_probs'] if boss else G['base_quality_probs'])
    if depth_bonus:
        shift=min(.10,.10*(1-math.exp(-(lv-1)/150)))
        probs[0]-=shift;probs[2]+=.6*shift;probs[3]+=.3*shift;probs[4]+=.1*shift
    if stress:probs=[probs[0]+probs[3]*.25+probs[4]*.25,*probs[1:3],probs[3]*.75,probs[4]*.75]
    q=choose(rng,probs) if quality is None else quality
    b=G['budget_by_slot'][slot]*G['quality_mult'][q]*(1-G['mechanic_reserve'][q])
    keys=rng.sample(AFFIXES[slot],G['affix_counts'][q])
    af=[]
    for key in keys:
        tier=choose(rng,G['tier_probs'])+1
        points=.56*b/len(keys)*G['tier_values'][tier-1]*rng.uniform(.9,1)
        af.append(Affix(key,tier,points*(.35 if starter else 1)))
    role=(region if region and rng.random()<.65 else rng.choice(mechanic_pool or ROLES)) if q>=3 else None
    item=Item(uid,slot,lv,q,.44*b*(.55 if starter else 1),tuple(af),effect=role if q==3 else None,setid=role if q==4 else None)
    item.check();return item
def kit(role,lv,policy='damage',q=1):
    items=[]
    for slot in range(6):
        b=G['budget_by_slot'][slot]*G['quality_mult'][q]*(1-G['mechanic_reserve'][q])
        pool=AFFIXES[slot]; preference=DEF if policy=='defense' else PREF[role]
        keys=sorted(pool,key=lambda x:preference.index(x) if x in preference else 99)[:G['affix_counts'][q]]
        af=tuple(Affix(k,3,.56*b/len(keys)*G['tier_values'][2]) for k in keys)
        item=Item(slot,slot,lv,q,.44*b,af,effect=role if q==3 else None,setid=role if q==4 else None)
        item.check();items.append(item)
    return items
def ratings(items,anchor,conversion=None):
    out=collections.Counter()
    for item in items:
        factor=rel(item.lv,anchor)*(1+G['enhance_a']*math.log1p(item.enh))
        out[BASE_KEYS[item.slot]]+=factor*item.base
        for a in item.affix:out[a.key]+=factor*a.points*(conversion or {}).get(a.key,1)
    return out
def bounded(x,cap,k=22):return cap*max(0,x)/(k+max(0,x))
def stat(role,level,anchor,items,stars=0,extra_rating=None,conversion=None,special=None):
    raw=P['classes'][role];r=rel(level,anchor);g=ratings(items,anchor,conversion)
    if extra_rating:
        for k,v in extra_rating.items():
            g[k]+=v*(conversion or {}).get(k,1)
            assert g[k]>=-1e-10
    # Stars provide limited ordinary rating via allocated flat budget, not quality multiplier.
    if stars:g['hp']+=min(stars,5)*1.5*r;g['attack']+=min(stars,5)*.5*r
    sets=sum(x.setid==role for x in items);effect=any(x.effect==role for x in items)
    special=special or {}
    base_power=raw['atk']*r
    return dict(dot_power=base_power+.6*g['attack']+special.get('dot_point',0)*g['dot'] if special else None,
        summon_power=base_power+.6*g['attack']+special.get('summon_point',0)*g['summon'] if special else None,
        heal_power=base_power+.6*g['attack']+special.get('heal_point',0)*g['heal'] if special else None,
        crit_multiplier=special.get('crit_multiplier',1.65),
        flatpen=special.get('flat_pen_point',0)*g['pen'],
        atk=raw['atk']*r+1.2*g['attack'],hp=raw['hp']*r+5*g['hp'],armor=raw['armor']*r+g['armor'],res=raw['res']*r+g['res'],period=raw['period'],
        crit=.08+bounded(g['crit'],.72,special.get('crit_k',22)),pen=bounded(g['pen'],.7) if not special else 0,haste=bounded(g['haste'],.7),shield=bounded(g['shield'],.9),heal=bounded(g['heal'],.9) if not special else 0,dot=bounded(g['dot'],1.1) if not special else 0,summon=bounded(g['summon'],1.1) if not special else 0,effect=effect,set2=sets>=2,set4=sets>=4)
def item_score(role,item,anchor,style='adaptive'):
    # Heuristic agent only. Role-profile and defence vs attack tradeoff, not player's universal gear score.
    v=ratings([item],anchor)
    weights=dict(attack=1.2,hp=.63,armor=.55,res=.5,crit=1.3,haste=1.5,pen=1.3,shield=.8,heal=.55,dot=.4,summon=.4)
    if role=='body':weights.update(hp=1.25,armor=.95,shield=1.1,attack=.8)
    if role=='medic':weights.update(heal=1.5,hp=.85)
    if role=='poison':weights['dot']=1.4
    if role=='summon':weights['summon']=1.4
    if style=='defense':
        for k in DEF:weights[k]*=1.35
        for k in ('attack','crit','pen','haste'):weights[k]*=.85
    return sum(v[k]*weights.get(k,1) for k in v)+(item.budget()*G['mechanic_reserve'][item.q]*.8 if item.effect==role or item.setid==role else 0)
@dataclass
class Unit:
    id:int;role:str;team:int;atk:float;maxhp:float;armor:float;res:float;period:float;crit:float=0;pen:float=0;haste:float=0;shield_gain:float=0;heal_bonus:float=0;dot_bonus:float=0;summon_bonus:float=0;effect:bool=False;set2:bool=False;set4:bool=False
    hp:float=0;shield:float=0;next:float=0;actions:int=0;crits:int=0;guard:float=-1;taunt:float=-1;mark:float=-1;buff:float=-1;shock:int=0;poisons:list=field(default_factory=list);summons:list=field(default_factory=list);damage:float=0;healed:float=0;procs:int=0;guards:int=0
def makehero(i,role,level,anchor,items,stars,extra_rating=None,conversion=None,special=None):
    st=stat(role,level,anchor,items,stars,extra_rating,conversion,special)
    u=Unit(i,role,0,st['atk'],st['hp'],st['armor'],st['res'],st['period']/(1+st['haste']),st['crit'],st['pen'],st['haste'],st['shield'],st['heal'],st['dot'],st['summon'],st['effect'],st['set2'],st['set4'],hp=st['hp'],next=.7+i*.1)
    for k in ('dot_power','summon_power','heal_power','flatpen','crit_multiplier'):setattr(u,k,st[k])
    return u
def power(u,key):
    return getattr(u,key+'_power',None) if getattr(u,key+'_power',None) is not None else u.atk
# Enemy shapes share same common scale hp/pressure; template role profiles define counter, not team-adjusted coefficients.
TEMPLATES={
 'melee':[(480,31,15,10,1.8,'melee')],
 'pack':[(205,14,10,10,2.1,'melee')]*3,
 'armor':[(560,28,65,10,2.0,'armor')],
 'ward':[(530,29,10,65,2.0,'ward')],
 'healer':[(360,25,12,12,1.8,'melee'),(240,13,10,10,2.2,'healer')],
 'burst':[(590,34,18,15,2.5,'burst')],
 'purge_flank':[(520,28,14,17,2.0,'flank'),(160,9,9,13,2.1,'purge')]
}
def enemy_units(kind,hp_scale,pressure):
    out=[]
    for i,(hp,atk,armor,res,period,role) in enumerate(TEMPLATES[kind]):
        hp*=hp_scale
        out.append(Unit(10+i,role,1,atk*pressure,hp,armor,res,period,hp=hp,next=1.4+i*.2))
    return out
def alive(units):return [u for u in units if u.hp>1e-8]
def low(units):return min(units,key=lambda u:u.hp/u.maxhp)
def target(units):return min(units,key=lambda u:(u.role!='healer',u.hp/u.maxhp))
def ward(u,n):u.shield=min(u.maxhp*B['ward_cap'],u.shield+max(0,n))
def heal(a,b,n,overflow=False):
    raw=max(0,n);n=raw*getattr(b,'heal_mult',1.0)
    x=min(n,b.maxhp-b.hp);b.hp+=x;a.healed+=x
    a.heal_attempted=getattr(a,'heal_attempted',0)+raw;a.overheal=getattr(a,'overheal',0)+max(0,n-x);a.heal_blocked=getattr(a,'heal_blocked',0)+(raw-n)
    if overflow:ward(b,(n-x)*.25)
class Addressed:
    def __init__(self,seed,root_only=False):self.seed=seed;self.n=collections.Counter();self.root_only=root_only
    def event(self,a,b,t):
        k=(a.id,b.id,a.actions) if self.root_only else (a.id,b.id,a.actions,t);n=self.n[k];self.n[k]+=1
        return random.Random(address(self.seed,*k,n))
def hit(a,b,coeff,typ,rng,t,critical=True):
    if isinstance(rng,Addressed):rng=rng.event(a,b,t)
    var=rng.uniform(1-B['damage_variance'],1+B['damage_variance'])
    crit=critical and rng.random()<a.crit
    if crit:a.total_crits=getattr(a,'total_crits',0)+1
    resist=max(0,(b.armor if typ=='phys' else b.res)*(1-a.pen)-getattr(a,'flatpen',0))
    mit=min(.8,max(0,resist)/(45+max(0,resist)))
    mult=(1.15 if b.mark>t else 1)*(1.13 if a.buff>t else 1)*(getattr(a,'crit_multiplier',1.65) if crit else 1)
    d=a.atk*coeff*var*(1-mit)*mult
    if b.guard>t:d*=1-B['guard_mitigation']
    apply(a,b,d);return crit
def apply(a,b,d):
    assert math.isfinite(d) and d>=0
    absorb=min(b.shield,d);b.shield-=absorb
    amt=min(b.hp,max(0,d-absorb));b.hp-=amt;a.damage+=amt+absorb
    b.taken=getattr(b,'taken',0)+amt;b.absorbed=getattr(b,'absorbed',0)+absorb
def battle(team,kind,seed,params,style='damage',level=30,anchor=30,loadout=None,pet='none',stars=None,pet_rank=0):
    rng=random.Random(seed)
    stars=stars or [0,0,0]
    gear_style='defense' if style in ('defense','defense_guard') else 'damage'
    party=[makehero(i,role,level,anchor,(loadout[i] if loadout is not None else kit(role,level,gear_style)),stars[i],params.get('rating_probe') if i==0 else None,params.get('conversion'),params.get('special_channels')) for i,role in enumerate(team)]
    foes=enemy_units(kind,params['hp_scale'],params['pressure'])
    dt=B['dt'];timeout=B['limit'];t=0.;max_events=0;max_procs=0
    school_sets=params.get('school_set_mechanics',False)
    r4=params.get('r4_mechanics',False)
    event_clock=params.get('event_clock',False)
    generic=params.get('generic_effects',False)
    if generic:
        for idx,a in enumerate(party):
            gear=loadout[idx] if loadout is not None else kit(a.role,level,gear_style)
            counts=collections.Counter(i.setid for i in gear if i.setid)
            a.effects={i.effect for i in gear if i.effect}|{k for k,v in counts.items() if v>=2};a.setcounts=counts
            a.effect=a.set2=a.set4=False
            a.shield_counter=0;a.crit_spent=0
    # Address every hit using separate actor action/target/time streams; branch calls cannot shift others.
    if r4:rng=Addressed(seed,root_only=event_clock)
    pet_actor=Unit(9,pet,0,14*rel(level,anchor)*(1+.025*min(5,pet_rank)),1,0,0,4,hp=1)
    hp_integral=0.;alive_integral=0.;event_times=0;action_ids=set();ndot=1.;nsummon=2.;npet=4.;pet_dmg=0.;pet_healed=0.;telegraph=-1;next_sweep=7.0 # shared periodic pressure; all challenged builds must account for it
    while t<timeout:
        if not alive(foes) or not alive(party):break
        prev=t
        if event_clock:
            t=round(min(timeout,ndot,nsummon,npet if pet!='none' else timeout,telegraph if telegraph>=0 else next_sweep,*[u.next for u in alive(party+foes)]),8)
            assert t>prev+1e-9,(t,prev,ndot,nsummon,npet,telegraph,next_sweep,[u.next for u in alive(party+foes)])
            hp_integral+=sum(u.hp/u.maxhp for u in party)/len(party)*(t-prev);alive_integral+=len(alive(party))/len(party)*(t-prev)
            event_times+=1;assert event_times<4096
        else:t=round(t+dt,5)
        events=0
        if params.get('enemy_hazard',False):
            for a in party:a.heal_mult=.70 if getattr(a,'curse_until',-1)>t else 1.0
        # independent source/expiry; tick once every second, bounded maximum10 stacks
        if (t>=ndot-1e-8 if event_clock else t.is_integer()):
            if event_clock:ndot+=1
            for b in alive(foes+party if params.get('enemy_hazard',False) else foes):
                b.poisons=[x for x in b.poisons if x[2]>t]
                for a,amt,expiry in b.poisons:apply(a,b,amt);events+=1
        if (t>=nsummon-1e-8 if event_clock else t%2==0):
            if event_clock:nsummon+=2
            for a in party:
                if generic and a.hp<=0:continue
                a.summons=[st for st in a.summons if st[1]>t]
                for amount,expiry in a.summons:
                    if alive(foes):apply(a,target(alive(foes)),amount);events+=1
        # enemy telegraphed shared sweep; burst uses stronger signal but longer period, not adapted to team
        if t>=next_sweep-1e-8 and telegraph<0:
            telegraph=round(t+(1.75 if kind=='burst' else 1.5),8)
        # party roots; guard/brace explicitly replaces attack, with opportunity cost. no free healing.
        for a in party:
            if a.hp<=0 or t<a.next-(1e-8 if event_clock else 0) or not alive(foes):continue
            assert a.period>=.5
            a.next=(round(t+a.period,8) if event_clock else a.next+a.period if params.get('cadence_continuous',False) else t+a.period);a.actions+=1;used=0
            if event_clock:
                key=(a.id,a.actions);assert key not in action_ids;action_ids.add(key)
            can_guard=style in ('adaptive','defense_guard')
            pending=telegraph>=0 and telegraph-t<=1.5
            if can_guard and ((pending and a.guard<telegraph) or (a.hp/a.maxhp<B['guard_threshold'] and a.actions%3==0)):
                a.guard=t+2.5;ward(a,a.maxhp*B['guard_hp_fraction']*(1+a.shield_gain))
                heal(a,a,a.maxhp*B['guard_heal']*(1+a.heal_bonus));a.guards+=1;events+=1;continue
            e=target(alive(foes))
            if generic:
                activated=False
                for effect in sorted(a.effects):
                    n=a.setcounts[effect];tier=4 if n>=4 else 2 if n>=2 else 1
                    if effect=='echo' and a.actions%(2 if tier==4 else 3)==0:
                        for _ in range(2):
                            if e.hp>0:hit(a,e,.82+(.12 if tier>=2 else 0),'phys',rng,t);events+=1
                        a.next+=.5;activated=True
                    elif effect=='fracture' and max(e.armor,e.res)>=45 and a.actions%(2 if tier==4 else 3)==0:
                        old=a.pen;a.pen=min(.85,a.pen+.4+(.15 if tier>=2 else 0))
                        hit(a,e,1.75,'phys' if e.armor<=e.res else 'magic',rng,t);a.pen=old;events+=1;activated=True
                    elif effect=='ember' and e.poisons and a.actions%(3 if tier==4 else 4)==0:
                        taken=e.poisons[:(3 if tier>=2 else 2)];e.poisons=e.poisons[len(taken):]
                        dmg=sum(x[1]*max(0,math.ceil(x[2]-t))*(1.0 if tier>=2 else .8) for x in taken)
                        apply(a,e,dmg);events+=1;activated=True
                    elif effect=='mirror' and a.shield_counter>=(1 if tier>=2 else 2):
                        a.shield_counter-=1 if tier>=2 else 2
                        hit(a,e,1.55+(.35 if tier==4 else 0),'phys',rng,t);events+=1;activated=True
                    elif effect=='hollow' and len(a.summons)<2 and a.actions%(3 if tier==4 else 4)==0:
                        a.summons.append((power(a,'summon')*(.8 if tier>=2 else .65)*(1+a.summon_bonus),t+8));events+=1;activated=True
                    elif effect=='lifeline' and low(alive(party)).hp/low(alive(party)).maxhp<(.72 if params.get('rescue_stance',False) and tier==4 else .55 if tier>=2 else .45) and ((params.get('rescue_stance',False) and tier==4) or a.actions%(2 if tier==4 else 3)==0):
                        a.heal_actions=getattr(a,'heal_actions',0)+1
                        heal(a,low(alive(party)),power(a,'heal')*(1.9 if params.get('rescue_stance',False) and tier==4 else 2.4 if tier>=2 else 1.9)*(1+a.heal_bonus),True);events+=1;activated=True
                    elif effect=='resonance' and sum(getattr(x,'total_crits',0) for x in party if x.id!=a.id)-a.crit_spent>=(2 if tier==4 else 3):
                        a.crit_spent+=2 if tier==4 else 3
                        for x in alive(party):x.buff=t+(6 if tier>=2 else 4)
                        events+=1;activated=True
                    if activated:
                        a.procs+=1;max_procs=max(max_procs,1);break
                if activated:continue
            if r4 and a.role=='sword' and (a.effect or a.set2) and a.actions%3==0:
                # replacement action not free follow-up; reserved gear and recovery are costs
                original_pen=a.pen
                if a.set2:a.pen=min(.85,a.pen+.25)
                hit(a,e,2.10 if a.set4 and e.hp/e.maxhp<.4 else 1.55,'phys',rng,t);a.pen=original_pen
                a.next+=.5;used+=1;events+=1
            elif a.role=='sword':
                crit=hit(a,e,1.12,'phys',rng,t);events+=1;e.mark=t+3
                a.crits+=int(crit)
                if a.crits>=(1 if school_sets and a.set4 else 2) and e.hp>0:
                    hit(a,e,.76+(.15 if a.effect else 0),'phys',rng,t,False);a.crits=0;used+=1;events+=1
            elif a.role=='thunder':
                if a.actions%(2 if (school_sets or r4) and a.set4 else 3)==0:
                    for e in alive(foes)[:3]:
                        k=min(3,len(e.poisons));e.poisons=e.poisons[k:]
                        hit(a,e,((.50 if a.set4 else .68)+.20*int(a.set2 and (k or e.shock))+.28*e.shock+.12*k if r4 and (a.effect or a.set2) else (.64 if school_sets and a.set4 else .8)+(.31 if school_sets and a.set2 else .27)*e.shock+.12*k+(.15 if a.effect else 0)),'magic',rng,t,False);e.shock=0;used+=1;events+=1
                else:hit(a,e,.78 if r4 and a.effect else .98,'magic',rng,t);e.shock=min(3,e.shock+1);events+=1
            elif a.role=='poison':
                hit(a,e,.30 if r4 and a.effect else .50,'magic',rng,t);events+=1
                if len(e.poisons)<10 and e.hp>0:
                    mit=min(.7,e.res/(45+e.res));amt=power(a,'dot')*.20*(1+a.dot_bonus)*(1-mit)
                    e.poisons.append((a,amt,t+(8 if r4 and a.effect else 6 if a.effect else 5)+(2 if r4 and a.set2 else 1 if school_sets and a.set2 else 0)));used+=1
                if (school_sets or r4) and a.set4 and a.actions%4==0 and e.hp>0:
                    owned=[st for st in e.poisons if st[0].id==a.id][:3]
                    for st in owned:e.poisons.remove(st)
                    pulse=sum(st[1]*max(0,math.ceil(st[2]-t))*(.8 if r4 else .6) for st in owned)
                    if pulse:apply(a,e,pulse);used+=1;events+=1
            elif a.role=='body':
                hit(a,e,.57 if r4 and a.effect else .84,'phys',rng,t);events+=1
                ward(a,a.maxhp*(.09+(.06 if r4 and a.effect else .02 if a.effect else 0)+(.04 if r4 and a.set2 else .02 if school_sets and a.set2 else 0))*(1+a.shield_gain));a.taunt=t+2.5
            elif a.role=='summon':
                hit(a,e,.42 if r4 and a.effect else .72,'magic',rng,t);events+=1
                if a.actions%(3 if r4 and a.set4 else 2)==0 and len(a.summons)<2:
                    count=min(2-len(a.summons),2 if r4 and a.set4 else 1)
                    for _ in range(count):
                        a.summons.append((power(a,'summon')*(.85 if r4 and a.effect else .57)*(1+a.summon_bonus),t+(9 if a.effect else 7)+(4 if r4 and a.set2 else 2 if school_sets and a.set2 else 0)));used+=1
                    if school_sets and a.set4 and e.hp>0 and used<3:hit(a,e,.35,'magic',rng,t,False);used+=1;events+=1
            elif a.role=='medic':
                e2=low(alive(party))
                if e2.hp/e2.maxhp<.78:
                    # spend entire action on healing; cannot spam forever due shared timeout and attack opportunity cost
                    a.heal_actions=getattr(a,'heal_actions',0)+1
                    amount=power(a,'heal')*(2.7 if r4 and a.effect else 2.05)*(.75 if r4 and a.set4 else 1)*(1+a.heal_bonus)*(1-params.get('sustain_cost',0)*.35)
                    overflow=max(0,amount-(e2.maxhp-e2.hp));heal(a,e2,amount,True);used+=1;events+=1
                    if r4 and a.set2:ward(e2,.35*overflow)
                    elif school_sets and a.set2:ward(e2,.10*overflow)
                    if r4 and a.set4:
                        other=[x for x in alive(party) if x.id!=e2.id]
                        if other:heal(a,low(other),amount*.5);used+=1;events+=1
                    if school_sets and a.set4 and e2.shield>0:e2.buff=t+2.5;used+=1
                else:hit(a,e,.56 if r4 and a.effect else .88,'magic',rng,t);events+=1
            elif a.role=='array':
                if not(r4 and a.set4 and a.actions%3==0):hit(a,e,.50 if r4 and a.effect else .80,'magic',rng,t);events+=1
                if a.actions%3==0:
                    for g in alive(party):g.buff=t+(7 if r4 and a.effect else 5 if a.effect else 4)+(2 if r4 and a.set2 else 1 if school_sets and a.set2 else 0)
                    e.mark=t+4;used+=1
                    if (school_sets or r4) and a.set4:
                        for ally in alive(party):ward(ally,(.10 if r4 else .05)*ally.maxhp);events+=1
                        used+=1
            # set mechanisms consume mechanic reserve, only 2- and 4-piece trigger once on eligible action
            if not school_sets and not r4 and a.set2 and a.actions%4==0 and used<3:ward(a,a.maxhp*.04);used+=1
            if not school_sets and not r4 and a.set4 and a.actions%4==0 and used<3 and alive(foes):hit(a,target(alive(foes)),.2,'magic',rng,t,False);used+=1;events+=1
            a.procs+=used;max_procs=max(max_procs,used)
        # apply telegraphed area pressure after player decision; attack scale shared across all enemies
        if telegraph>=0 and t>=telegraph-1e-8 and alive(foes):
            e=alive(foes)[0]
            for a in alive(party):hit(e,a,params['sweep']*(1.5 if kind=='burst' else 1),'magic',rng,t,False);events+=1
            # Guard only affects current time-limited attack; no repeat or free extension.
            telegraph=-1;next_sweep=t+(7 if kind=='burst' else 6)
        for e in foes:
            if e.hp<=0 or t<e.next-(1e-8 if event_clock else 0) or not alive(party):continue
            e.actions+=1;e.next=round(t+e.period,8) if event_clock else t+e.period
            if event_clock:
                key=(e.id,e.actions);assert key not in action_ids;action_ids.add(key)
            if e.role=='healer' and e.actions%2==0:
                ally=low(alive(foes));heal(e,ally,e.atk*2.65);events+=1;continue
            if e.role=='purge' and e.actions%2==0:
                for u in foes:u.poisons=[];u.shock=0;u.mark=-1
                events+=1;continue
            group=alive(party)
            if e.role=='flank' and e.actions%3==0:a=group[-1]
            elif kind=='pack':a=group[(e.id-10)%len(group)]
            else:a=next((x for x in group if x.role=='body' and x.taunt>t),group[0])
            pre_shield=a.shield
            hit(e,a,1,'magic' if kind=='ward' else 'phys',rng,t,False);events+=1
            if e.role=='plague' and e.actions%3==0 and a.hp>0:
                if len(a.poisons)<3:a.poisons.append((e,e.atk*.22,t+5));events+=1
                a.curse_until=t+5;a.heal_mult=.70
            if generic and pre_shield>a.shield:a.shield_counter=min(4,a.shield_counter+1)
            if a.role=='body' and a.hp>0 and e.hp>0:
                hit(a,e,.63 if r4 and a.set4 and pre_shield>a.shield else .45 if r4 and a.effect and pre_shield>a.shield else .36 if school_sets and a.set4 and pre_shield>a.shield else .18,'phys',rng,t,False);events+=1
        if pet!='none' and (t>=npet-1e-8 if event_clock else t%4==0) and alive(foes) and alive(party):
            if event_clock:npet+=4
            a=pet_actor;e=target(alive(foes));s=pet_actor.atk
            if pet=='bird':d=s*(.65 if e.shock else .30);apply(a,e,d);pet_dmg+=d
            elif pet=='turtle':u=low(alive(party));ward(u,u.maxhp*(.07+.005*min(5,pet_rank)))
            elif pet=='fox':e.mark=t+3+.25*min(5,pet_rank)
            elif pet=='wood':u=low(alive(party));prev=u.hp;heal(a,u,s*.7);pet_healed+=u.hp-prev
            elif pet=='fire':k=min(2,len(e.poisons));e.poisons=e.poisons[k:];d=s*(.32+.15*k);apply(a,e,d);pet_dmg+=d
            events+=1
        if not event_clock:hp_integral+=sum(u.hp/u.maxhp for u in party)/len(party)*dt;alive_integral+=len(alive(party))/len(party)*dt
        max_events=max(max_events,events);assert max_events<=B['tick_events_cap'] and max_procs<=B['root_proc_cap']
        for u in party+foes:
            assert -1e-7<=u.hp<=u.maxhp+1e-7 and 0<=u.shield<=u.maxhp*B['ward_cap']+1e-7
            assert len(u.poisons)<=10 and len(u.summons)<=2 and math.isfinite(u.hp)
    win=not alive(foes)
    return {'win':int(win),'duration':min(t,timeout),'failure':'win' if win else 'dead' if not alive(party) else 'timeout',
      'enemy_hp':sum(u.hp for u in foes)/sum(u.maxhp for u in foes),'team_hp':sum(u.hp for u in party)/sum(u.maxhp for u in party),
      'guard_actions':sum(u.guards for u in party),'damage':sum(u.damage for u in party),'healed':sum(u.healed for u in party),'heal_attempted':sum(getattr(u,'heal_attempted',0) for u in party),'overheal':sum(getattr(u,'overheal',0) for u in party),'heal_blocked':sum(getattr(u,'heal_blocked',0) for u in party),'heal_actions':sum(getattr(u,'heal_actions',0) for u in party),'actor_damage':party[0].damage,'actor_healed':party[0].healed,'actor_hp':party[0].hp/party[0].maxhp,'actor_taken':getattr(party[0],'taken',0)/party[0].maxhp,'actor_absorbed':getattr(party[0],'absorbed',0)/party[0].maxhp,'hp_time_mean':hp_integral/max(dt,t),'alive_time_mean':alive_integral/max(dt,t),'event_times':event_times,'root_actions':len(action_ids),'proc_count':sum(u.procs for u in party),'actions':sum(u.actions for u in party),'max_events':max_events,'max_procs':max_procs,'pet_damage':pet_dmg,'pet_healing':pet_healed}

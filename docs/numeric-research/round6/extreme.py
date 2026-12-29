"""Log-domain dominance preflight. Only prove win/loss for candidate rules; do not approximate other battles."""
from core import *
def gap(x,y):
 assert x>=1 and y>=1
 return S['a']*(x-y)+S['b']*math.log((S['k']+x-1)/(S['k']+y-1))
def classify(team,kind,lv,anchor,gear,params,stars=None,pet_rank=0):
 # Normal domain stays exact; use proof only if all relevant scaling is large enough to require it.
 gg=[gap(lv,anchor),*[gap(i.lv,anchor) for g in gear for i in g]]
 if max(map(abs,gg))<=45:return dict(status='exact_required')
 enemy_hp=[x[0]*params['hp_scale'] for x in TEMPLATES[kind]]
 # Lower bound: all three first actions are direct strikes; no guard/sweep/pet/foe until 1.4s;
 # min base atk15, min coefficient .5, variance=.92, resist mitigation<=.8.
 # Number of foes<=3 and no first-action mechanic bypass in accepted A/B/D/E/F.
 log_low=math.log(.5*.92*.2*min(P['classes'][r]['atk'] for r in team))+gg[0]
 if gg[0]>45 and log_low>math.log(max(enemy_hp)) and len(enemy_hp)<=3:
    return dict(status='proven_win',duration=.7+.1*(len(enemy_hp)-1),reason='all first direct hits exceed any foe HP before first incoming action',min_log_hit=log_low,max_log_foe=math.log(max(enemy_hp)))
 # Upper bound: in released research mechanics, every event damage<=100 * any offensive power.
 # 4096 timestamps * 128 events: intentionally loose. Each actor base and item contribution bounded by max coefficient.
 # compute logsumexp without evaluating the large scaling. Guard/heal/reflect use no foe-max-hp damage.
 conv=params.get('conversion',{});spec=params.get('special_channels',{})
 coeff=max([1,3.5,*conv.values(),*[v for k,v in spec.items() if k.endswith('_point')]])
 logs=[gg[0]+math.log(100)]; # base atk, stars, pet included with generous 100 per hero
 for g in gear:
    for i in g:
        i.check()
        mult=1+G['enhance_a']*math.log1p(i.enh)
        logs.append(gap(i.lv,anchor)+math.log(max(.01,i.budget()*mult*coeff*3)))
 mx=max(logs);logpower=mx+math.log(sum(math.exp(v-mx) for v in logs))
 log_dmg=logpower+math.log(4096*128*100)
 if log_dmg<math.log(min(enemy_hp)):
    return dict(status='proven_no_kill',reason='upper bound on all event damage below smallest enemy HP; no clear possible',max_log_damage=log_dmg,min_log_foe=math.log(min(enemy_hp)))
 return dict(status='unsupported_large_gap',reason='mixed/ambiguous large relative levels; require extended representation, no result invented')
def main():
 params=json.loads((R/'locked-candidate.json').read_text())['params'];team=('sword','medic','summon')
 cases=[]
 for lv,anchor,gear_lv in [(1,1,1),(1,10**9,1),(10**9,1,1),(1,10**9,10**9),(10**9,10**9,10**9)]:
    gear=[kit(r,gear_lv) for r in team]
    x=classify(team,'pack',lv,anchor,gear,params);cases.append(dict(lv=lv,anchor=anchor,gear_lv=gear_lv,**x))
 assert [x['status'] for x in cases]==['exact_required','proven_no_kill','proven_win','unsupported_large_gap','exact_required']
 (R/'extreme-results.json').write_text(json.dumps(cases,indent=2));print(cases)
if __name__=='__main__':main()

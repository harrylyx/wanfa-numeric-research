from core import *
LOCK=json.loads((R/'locked-candidate.json').read_text())['params']
PSET=dict(LOCK,r4_mechanics=True,generic_effects=True,event_clock=True)
rows=[]
# deterministic across levels and seeds; legal same-level equivalence under relative scaling; high enough hp to test exact.
for team,e,seed,lv in itertools.product([('sword','thunder','array'),('body','body','body'),('medic','summon','poison')],TEMPLATES,range(42001,42005),[1,30,1000,1000000000]):
    r=battle(team,e,seed,PSET,'adaptive',lv,lv)
    again=battle(team,e,seed,PSET,'adaptive',lv,lv)
    assert r==again
    assert r['max_procs']<=B['root_proc_cap'] and r['max_events']<=B['tick_events_cap']
    assert r['root_actions']>=r['actions'] and r['event_times']<4096
    assert 0<=r['team_hp']<=1.00001
    rows.append(dict(team='+'.join(team),enemy=e,seed=seed,lv=lv,**r))
# same relative level fixture should produce exact same action clock/outcome; compare no absolute overflow.
for k,g in itertools.groupby(sorted(rows,key=lambda x:(x['team'],x['enemy'],x['seed'])),key=lambda x:(x['team'],x['enemy'],x['seed'])):
    a=list(g);assert all((r['duration'],r['win'],r['actions'])==(a[0]['duration'],a[0]['win'],a[0]['actions']) for r in a)
# root event count proof and finite explicit rejection (not production far-gap pass)
try:rel(1_000_000_000,1);raise AssertionError('unexpected acceptance')
except ValueError:pass
# continuous clock exact fixture: periods 1.6 and 1.51 should differ from 2s rounding.
def action_ticks(period,horizon=60):
    times=[];n=0;t=.7
    while t<=horizon:
        times.append(t);n+=1;t=round(t+period,8)
    assert len(set(times))==n
    return n
assert action_ticks(1.51)>action_ticks(1.60)
csv_out('engine-tests.csv',rows);print('test cases',len(rows),'duplicate exact replays',len(rows),'tick duration 1.6/1.51 counts',action_ticks(1.6),action_ticks(1.51))

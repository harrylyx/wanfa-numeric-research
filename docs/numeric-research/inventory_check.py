"""Isolated inventory/cap counterexamples; never touches production save."""
import random,math,csv,statistics,pathlib
from research import G,C,weighted
ROOT=pathlib.Path(__file__).parent
# Use the measured 0.85 base-power, 100% win, 23.5s mean bench.
# Constant renewal mean is a surrogate, not claim every fight takes the mean.
h=8;attempts=int(h*3600/(23.5+C['rest_s']))
rows=[]
for seed in range(7001,7101):
    rng=random.Random(seed);drops=[]
    for i in range(attempts):
        if rng.random()<G['drop_probability']:drops.append(((i+1)*(23.5+C['rest_s'])/3600,weighted(rng,G['quality_weights'])))
    for mode in ('unfiltered_100','ordinary_blue_100','escrow_prototype'):
        retained=0;salvaged=0;stopped=False;stopped_h=8.0
        for t,q in drops:
            if mode!='unfiltered_100' and q<=1:salvaged+=1
            else:retained+=1
            if mode!='escrow_prototype' and retained>=101:stopped=True;stopped_h=t;break
        rows.append({'seed':seed,'mode':mode,'scheduled_hours':8,'drops_generated_full_horizon':len(drops),'stopped':int(stopped),'stop_hour':round(stopped_h,4),'kept':retained,'salvaged':salvaged})
# Theoretical upper bound from shortest fight+rest, including a partially completed fight at start.
max_battles=math.floor(28800/(C['tick_s']+C['rest_s']))+1
max_items=max_battles*2
assert all(r['kept']<=max_items for r in rows if r['mode']=='escrow_prototype')
with (ROOT/'inventory-risk.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for mode in ('unfiltered_100','ordinary_blue_100','escrow_prototype'):
    rs=[r for r in rows if r['mode']==mode]
    print(mode,'stop=',sum(r['stopped'] for r in rs),'median_h=',statistics.median(r['stop_hour'] for r in rs),'median_items=',statistics.median(r['kept'] for r in rs))
print('max_items_for_one_8h_session',max_items)

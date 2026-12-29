import economy as e,time
from core import *
e.FLOW=e.DEPTH=e.BUDGET=e.GENERIC=True;e.E.update(e.FLOW_CFG['overrides']);e.E.update(e.BUDGET_CFG['overrides']);e.ACTIVE_CONFIG=json.loads((R/'candidate-locked.json').read_text())
rows,first,ledger,state=e.run(56001,'active',90)
old=next(x for x in csv.DictReader(open(R/'economy-paths-budget-generic.csv')) if x['policy']=='active' and x['seed']=='56001' and x['calendar_s']=='7776000')
assert str(rows[-1]['ledger_hash'])==old['ledger_hash'] and str(rows[-1]['wins'])==old['wins'] and str(rows[-1]['cold'])==old['cold']
print('90d candidate replay same ledger hash',rows[-1]['ledger_hash'],'wins',rows[-1]['wins'],'cold',rows[-1]['cold'])
cold=state.cold;ms=[];rng=random.Random(1)
for _ in range(200):
 i=rng.randrange(len(cold.batches));start=time.monotonic();p=cold.page(i,0,50);ms.append((time.monotonic()-start)*1000)
print('batches',len(cold.batches),'page50 median ms',quant(ms,.5),'P90',quant(ms,.9),'compressed payload',cold.byte_size(),'metadata',cold.summary_bytes())
# Explicit UI-like filtered summary by quality without decompressing.
start=time.monotonic();sumq=collections.Counter()
for b in cold.batches:sumq.update(b['summary']['quality'])
summary_ms=(time.monotonic()-start)*1000
print('summary scan ms',summary_ms,dict(sumq))
(R/'archive-benchmark-results.json').write_text(json.dumps(dict(ledger_hash=rows[-1]['ledger_hash'],wins=rows[-1]['wins'],cold=rows[-1]['cold'],batch_count=len(cold.batches),page50_p50_ms=quant(ms,.5),page50_p90_ms=quant(ms,.9),compressed_bytes=cold.byte_size(),metadata_bytes=cold.summary_bytes(),summary_scan_ms=summary_ms,quality_counts=dict(sumq)),indent=2))

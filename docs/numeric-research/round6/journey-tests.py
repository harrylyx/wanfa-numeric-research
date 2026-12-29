import economy as e
from core import *
e.FLOW=e.DEPTH=e.BUDGET=e.GENERIC=True
e.E.update(e.FLOW_CFG['overrides']);e.E.update(e.BUDGET_CFG['overrides'])
e.ACTIVE_CONFIG=json.loads((R/'candidate-locked.json').read_text())
# Real same-seed 1h path determinism. Exclude runtime metadata; verify state hash & UID ownership.
a=e.run(55001,'active',1)[3];b=e.run(55001,'active',1)[3]
assert a.uid==b.uid and a.ledger.checksum==b.ledger.checksum
assert a.gear==b.gear and a.bag==b.bag and a.cold.ids==b.cold.ids
assert a.cold.batches==b.cold.batches
# Move one item to archive then user explicit retrieval, no repeated release. Pick active item not equipped.
x=next(iter(a.bag.values()));a.popbag(x.uid);a.cold.add(x);a.cold.flush();loc=a.cold.locations[x.uid]
before=len(a.bag);assert a.claim_from_cold(*loc,'claim-test')=='claimed'
assert a.claim_from_cold(*loc,'claim-test') in ('no_change','hot_full')
assert x.uid in a.bag and len(a.bag)==before+1
# Security: disable screening (pure idle does not auto-debit). Saved items exact raw.
z=e.Journey(55002,'pure_idle')
for n in range(700):
    i=roll_item(z.rng['loot'],z.nextuid(),1,mechanic_pool=e.POOL);z.receive(i)
z.cold.flush();assert len(z.cold.ids)==700 and z.salvages==0
z.check()
# Compact archive capacity test by temporarily lowering configured cap; no new item lost, explicit pause checked.
import archive as ar
prior=ar.MAX_COLD;ar.MAX_COLD=5
c=e.Journey(55003,'pure_idle')
for _ in range(6):c.receive(roll_item(c.rng['loot'],c.nextuid(),1,mechanic_pool=e.POOL))
assert c.paused_full and c.cold.pending is not None and len(c.cold.ids)==6
c.check();before=c.wins;c.farm(3600);assert c.wins==before and c.ledger.ops['archive_full_paused']==1
ar.MAX_COLD=prior
print('journey checks passed. deterministic 1d same seed, exact claim retry, pure idle 700, explicit 6th overflow pause')
a=e.Journey(55011,'active');a.level=30;a.floor=30
before=[kit(r,30,quality if False else 'damage',0) for r in a.roles]
after=[kit(r,30,'damage',3) for r in a.roles]
ra=a.battle(30,'armor',e.LOCK,55012,loadout=before)
rb=a.battle(30,'armor',e.LOCK,55012,loadout=after)
assert ra!=rb, 'preview ignores supplied gear'
print('alternate loadout changes battle: preview argument verified')
# Cold cap clear/resume explicit on formerly idle player; exact pending preserved.
ar.MAX_COLD=5
c=e.Journey(55013,'pure_idle')
for n in range(6):c.receive(roll_item(c.rng['loot'],c.nextuid(),1,mechanic_pool=e.POOL))
c.cold.flush();c.farm(3600);assert c.blocked_seconds==3600
uid=c.cold.page(0,0,1)[0].uid
assert c.claim_from_cold(0,0,'resume-test')=='claimed'
assert uid in c.bag and not c.paused_full and c.cold.pending is None
c.check();ar.MAX_COLD=prior
print('explicit cold full pause seconds + manual claim/resume passed')

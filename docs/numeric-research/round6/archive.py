"""Cold storage stores exact actual awarded item data compressed in immutable finite batches.
No re-roll. UID ownership tracked for research; production can use indexed batch/offset + transactional cursor.
"""
from core import *
import zlib
MAX_COLD=200000
BATCH=256
HOT=480
VERSION='r6-awarded-v1'
def unpack(row):
 return Item(row['uid'],row['slot'],row['lv'],row['q'],row['base'],tuple(Affix(**x) for x in row['affix']),row['enh'],row['effect'],row['setid'],row['lockindex'])
class Archive:
 def __init__(self):
    self.rows=[];self.row_protected=[];self.batches=[];self.ids=set();self.locations={};self.protected_ids=set();self.claims=set();self.claimed=set();self.pending=None;self.peak=0;self.config=hashlib.sha256((R/'parameters.json').read_bytes()).hexdigest()
 def flush(self):
    if not self.rows:return
    blob=zlib.compress(json.dumps([asdict(x) for x in self.rows],separators=(',',':')).encode(),6)
    summary={'quality':dict(collections.Counter(str(x.q) for x in self.rows)),'slot':dict(collections.Counter(str(x.slot) for x in self.rows)),'mechanism':dict(collections.Counter(x.effect or x.setid or 'none' for x in self.rows)),'awarded_levels':[min(x.lv for x in self.rows),max(x.lv for x in self.rows)],'protected':sum(self.row_protected)}
    self.batches.append({'version':VERSION,'config':self.config,'blob':blob,'count':len(self.rows),'remaining':len(self.rows),'summary':summary})
    self.rows=[];self.row_protected=[]
 def add(self,item,protected=False):
    assert item.uid not in self.ids
    if protected or not eligible(item):self.protected_ids.add(item.uid)
    if len(self.ids)>=MAX_COLD:
        assert self.pending is None
        self.pending=item;self.ids.add(item.uid);self.locations[item.uid]=(-1,0);return False
    self.locations[item.uid]=(len(self.batches),len(self.rows));self.rows.append(item);self.row_protected.append(bool(protected or not eligible(item)));self.ids.add(item.uid);self.peak=max(self.peak,len(self.ids))
    if len(self.rows)>=BATCH:self.flush()
    return True
 def resume_pending(self):
    if self.pending is None:return len(self.ids)<MAX_COLD
    if len(self.ids)>MAX_COLD:return False
    item=self.pending;self.pending=None
    protection=item.uid in self.protected_ids;self.protected_ids.discard(item.uid)
    self.ids.remove(item.uid);del self.locations[item.uid]
    return self.add(item,protected=protection)
 def page(self,bid,start,n):
    b=self.batches[bid];assert b['version']==VERSION and b['config']==self.config
    return [unpack(x) for i,x in enumerate(json.loads(zlib.decompress(b['blob']))[start:start+n],start) if self.locations.get(x['uid'])==(bid,i)]
 def claim(self,bid,offset,request_id):
    # In-memory transaction proof only; caller must move into hot atomically. Old claim IDs never release a second item.
    if request_id in self.claims:return None
    self.claims.add(request_id)
    xs=self.page(bid,offset,1)
    if not xs:return None
    x=xs[0];self.ids.remove(x.uid);del self.locations[x.uid];self.claimed.add(x.uid);bb=self.batches[bid];bb['remaining']-=1
    for cat,key in (('quality',str(x.q)),('slot',str(x.slot)),('mechanism',x.effect or x.setid or 'none')):bb['summary'][cat][key]-=1
    if x.uid in self.protected_ids:bb['summary']['protected']-=1;self.protected_ids.remove(x.uid)
    return x
 def summary_bytes(self):return len(json.dumps([{k:v for k,v in b.items() if k!='blob'} for b in self.batches],separators=(',',':')))
 def byte_size(self):return sum(len(b['blob']) for b in self.batches)+len(json.dumps([asdict(x) for x in self.rows],separators=(',',':')))
def eligible(item):return item.q<=1 and item.enh==0 and item.lockindex<0 and not any(a.tier>=4 for a in item.affix)
def dominance(a,b):
 if not eligible(b) or (a.slot,a.q,a.effect,a.setid)!=(b.slot,b.q,b.effect,b.setid) or a.lv<b.lv:return False
 x,y=ratings([a],b.lv),ratings([b],b.lv);ks=set(x)|set(y)
 return all(x[k]>=y[k]-1e-8 for k in ks) and (a.lv>b.lv or any(x[k]>y[k]+1e-8 for k in ks))
def selftest():
 a=Archive();rng=random.Random(42100);old=[roll_item(rng,i,30) for i in range(600)]
 for i in old:a.add(i)
 a.flush();assert a.page(0,0,20)==old[:20];assert a.page(0,0,20)==old[:20]
 assert a.claim(0,0,'request-1')==old[0];assert a.claim(0,0,'request-1') is None and a.claim(0,0,'request-2') is None
 assert len(a.ids)==599
 a.add(old[0]);a.flush();assert a.page(0,0,1)==[];assert a.page(len(a.batches)-1,0,1)==[old[0]]
 a.batches[0]['version']='unknown'
 try:a.page(0,0,1);raise RuntimeError('version accepted')
 except AssertionError:pass
 print('Archive selftest: immutable actual items, version reject, repeat claim and offset protection passed')
if __name__=='__main__':selftest()

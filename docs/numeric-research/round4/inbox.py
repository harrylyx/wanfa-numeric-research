"""Deterministic batch protocol research only. Versioned generation fixed at award, not at claim."""
from core import *
import time,zlib
ENGINE_ID='r4-loot-v1'
CONFIG_SHA=hashlib.sha256((R/'parameters.json').read_bytes()).hexdigest()
CAP=2000;ARCHIVE_MAX=200_000
@dataclass
class Batch:
    id:int;seed:int;start_uid:int;count:int;level:int;version:str=ENGINE_ID;config_sha:str=CONFIG_SHA;cursor:int=0
    def item(self,index):
        assert 0<=index<self.count and self.version==ENGINE_ID and self.config_sha==CONFIG_SHA
        uid=self.start_uid+index
        return roll_item(random.Random(address(self.seed,index)),uid,self.level,depth_bonus=True)
    def pages(self,start,size=50):return [self.item(i) for i in range(start,min(self.count,start+size))]
class Inbox:
    def __init__(self):
        self.batches=[];self.nextuid=1;self.claimed=set();self.salvaged=set();self.bag={};self.protected=set();self.credits=collections.Counter();self.first=set();self.equipped=set();self.remainder=collections.Counter();self.granted=0;self.opt_in=False
    def award(self,count,level,seed):
        # Caller must retain unadvanced simulation cursor when rejected.
        if self.granted-len(self.claimed)+count>ARCHIVE_MAX:return False
        self.batches.append(Batch(len(self.batches)+1,seed,self.nextuid,count,level));self.nextuid+=count;self.granted+=count;return True
    def protect(self,i):
        k=(i.slot,i.effect,i.setid)
        first=bool((i.effect or i.setid) and k not in self.first)
        if first:self.first.add(k)
        return first or i.uid in self.equipped or i.q>=2 or i.lockindex>=0 or i.enh>0 or any(a.key in ('haste','crit') and a.tier>=5 for a in i.affix)
    def dominance(self,a,b):
        if (a.slot,a.q,a.effect,a.setid)!=(b.slot,b.q,b.effect,b.setid) or a.lv<b.lv:return False
        x,y=ratings([a],150),ratings([b],150);keys=set(x)|set(y)
        return all(x[k]>=y[k] for k in keys) and (a.lv>b.lv or any(x[k]>y[k] for k in keys))
    def destroy(self,i):
        assert self.opt_in and i.uid not in self.protected and i.uid not in self.equipped and i.q<2 and i.uid not in self.salvaged
        self.salvaged.add(i.uid)
        for key in ('iron','essence'):
            x=E['salvage_'+key][i.q]*.075+self.remainder[key];n=math.floor(x+1e-10);self.remainder[key]=x-n;self.credits[key]+=n
    def claim(self,bid,limit,request_id,expected_cursor):
        b=self.batches[bid-1]
        # optimistic transaction cursor prevents re-execution after retry. request_id audit is metadata.
        if expected_cursor!=b.cursor:return {'status':'already_advanced','claimed':0}
        n=0
        for i in range(b.cursor,min(b.count,b.cursor+limit)):
            it=b.item(i);protect=self.protect(it)
            if protect:self.protected.add(it.uid)
            # choose *only* conservative opt-in; if no space leave cursor unchanged and pending in batch.
            discard=False
            if self.opt_in and not protect:
                cand=[x for x in self.bag.values() if x.slot==it.slot and x.q==it.q]
                discard=any(self.dominance(x,it) for x in cand)
                if not discard:
                    for x in cand:
                        if x.uid not in self.protected and self.dominance(it,x):del self.bag[x.uid];self.destroy(x)
            if not discard and len(self.bag)>=CAP:break
            assert it.uid not in self.claimed
            self.claimed.add(it.uid)
            if discard:self.destroy(it)
            else:self.bag[it.uid]=it
            b.cursor+=1;n+=1
        self.verify()
        return {'status':'full' if b.cursor<b.count and len(self.bag)>=CAP else 'ok','claimed':n}
    def verify(self):
        assert set(self.bag).isdisjoint(self.salvaged) and self.protected.isdisjoint(self.salvaged)
        assert set(self.bag)|self.salvaged==self.claimed
        assert sum(b.cursor for b in self.batches)==len(self.claimed)
        assert self.granted==sum(b.count for b in self.batches)
    def serial(self):return json.dumps([asdict(b) for b in self.batches],separators=(',',':')).encode()
def run():
    res=[]
    for seed in range(29001,29009):
        for horizon in (1,90):
            x=Inbox()
            # Independently stress 8h at 600 items and 90 sessions at fixed 600/day, not real battle count.
            for d in range(horizon):
                assert x.award(600,150+d//3,address(seed,d))
            # Compare same deterministic sample across views/reload; exact lower-level config retained.
            first=x.batches[0].pages(0);assert first==x.batches[0].pages(0)
            b=Batch(**json.loads(x.serial())[0]);assert b.pages(0)==first
            wrong=replace(b,config_sha='future')
            try:wrong.item(0);raise AssertionError('cross-version re-roll')
            except AssertionError as er:
                assert str(er)!='cross-version re-roll'
            start=time.monotonic();page=x.batches[-1].pages(0);page_ms=(time.monotonic()-start)*1000
            # claim 8h and then bounded pages; retry same expected cursor and revoke screening.
            n=0
            x.opt_in=True
            for bat in x.batches[:15]:
                c=bat.cursor;r=x.claim(bat.id,bat.count,f'{seed}-{bat.id}',c);n+=r['claimed']
                if r['claimed']:assert x.claim(bat.id,bat.count,'retry',c)['claimed']==0
                if r['status']=='full':break
            start_salv=len(x.salvaged);x.opt_in=False
            bat=next((a for a in x.batches if a.cursor<a.count),None)
            if bat:x.claim(bat.id,50,'unscreened',bat.cursor)
            assert len(x.salvaged)==start_salv
            # Quantify metadata alone vs raw item JSON for representative 600 items; bag and transaction records separate.
            raw=json.dumps([asdict(x.batches[0].item(i)) for i in range(600)],separators=(',',':')).encode()
            # Reject cap overflow; no extra award/UID advance.
            before=x.nextuid;assert not x.award(ARCHIVE_MAX+1,150,1);assert x.nextuid==before
            x.verify()
            res.append(dict(seed=seed,days=horizon,granted=x.granted,claimed=len(x.claimed),bag=len(x.bag),salvaged=len(x.salvaged),pending=x.granted-len(x.claimed),archive_bytes=len(x.serial()),archive_zlib=len(zlib.compress(x.serial())),raw600_bytes=len(raw),raw600_zlib=len(zlib.compress(raw)),active_bag_bytes=len(json.dumps([asdict(i) for i in x.bag.values()],separators=(',',':'))),page_ms=page_ms,iron=x.credits['iron'],essence=x.credits['essence']))
    csv_out('inbox-results.csv',res);print('protocol cases',len(res))
if __name__=='__main__':run()

from response import *
def read(n):
 rows=list(csv.DictReader(open(R/n)))
 for r in rows:
  for k in ['lv','seed','delta','win']:r[k]=int(r[k])
  for k in ['progress','survival','support','damage','alive','actor_hp','actor_taken','actor_absorbed','base_rating']:r[k]=float(r[k])
 return rows
def main():
 r=read('response-dev.csv');u=read('response-heldout.csv')
 out=[];slopes=[]
 for label,data in (('dev',r),('holdout',u)):
    for arm in sorted(set(x['arm'] for x in data)):
        z=[x for x in data if x['arm']==arm];d={(x['role'],x['enemy'],x['lv'],x['seed'],x['attribute'],x['delta']):x for x in z}
        dif=collections.defaultdict(list);center=collections.defaultdict(list)
        for x in z:
            k=x['attribute'];p=(x['role'],x['enemy'],x['lv'],x['seed'])
            if k=='none' or x['delta']<=0 or not relevant(k,*p[:2]):continue
            q=x['delta'];b=d[(*p,'none',0)];atk=d[(*p,'attack',q)]
            diff=(x['progress']-atk['progress'])/max(1,atk['progress']);sv=x['survival']-atk['survival']
            dif[(k,*p[:3],q)].append((diff,sv,x['support']-atk['support']))
            if (minus:=d.get((*p,k,-q))) is not None:
                center[k].append((utility(x,b,k)-utility(minus,b,k))/(2*q))
        for k in KEYS:
            pairs=[(c,avg([x[0] for x in a]),avg([x[1] for x in a]),avg([x[2] for x in a])) for c,a in dif.items() if c[0]==k]
            pos=[p for p in pairs if p[1]>=.03 or p[2]>=.03]
            med=statistics.median([p[1] for p in pairs]) if pairs else 0
            out.append(dict(label=label,arm=arm,key=k,appropriate_cells=len(pairs),useful_cells=len(pos),relative_progress_median=med,max_progress=max([p[1] for p in pairs],default=0),max_survival=max([p[2] for p in pairs],default=0),max_support=max([p[3] for p in pairs],default=0)))
            x=center[k]
            if x:slopes.append(dict(label=label,arm=arm,attribute=k,n=len(x),p10=quant(x,.1),p50=quant(x,.5),p90=quant(x,.9),positive_fraction=avg([p>0 for p in x])))
 csv_out('response-summary.csv',out);csv_out('central-slopes.csv',slopes)
if __name__=='__main__':main()

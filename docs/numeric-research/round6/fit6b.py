from core import *
LOCK=json.loads((R/'locked-candidate.json').read_text())['params']
CFG=json.loads((R/'dev6b.json').read_text())
ATTR=('attack','hp','armor','res','crit','haste','pen','shield','heal','dot','summon')
def applicable(k,team,e):
 r=team[0]
 if k=='dot':return r=='poison'
 if k=='summon':return r=='summon'
 if k=='heal':return r=='medic' or e=='burst'
 if k=='armor':return e in ('armor','burst')
 if k=='res':return e in ('ward','burst')
 if k=='pen':return e in ('armor','ward')
 return True
def run():
 rows=[];summary=[]
 for cand,config in CFG['candidate'].items():
    conv=config['conversion'];special=config['special']
    rr=[]
    for t,e,seed,p,k in itertools.product(CFG['teams'],CFG['enemy'],CFG['seed'],CFG['pressure'],('baseline',*ATTR)):
        if k not in ('baseline','attack') and not applicable(k,t,e):continue
        params=dict(LOCK,r4_mechanics=True,generic_effects=True,event_clock=True,conversion=conv,special_channels=special,pressure=LOCK['pressure']*p,rating_probe={k:CFG['points']} if k!='baseline' else None)
        r=battle(t,e,seed,params,'adaptive',CFG['level'],CFG['level'])
        rr.append(dict(candidate=cand,team='+'.join(t),enemy=e,seed=seed,pressure=p,attribute=k,progress=(1-r['enemy_hp'])*3600/(r['duration']+3),**r))
    rows+=rr;csv_out('dev6b-raw.csv',rows)
    base=[x for x in rr if x['attribute']=='baseline']
    basestats={p:avg([x['win'] for x in base if x['pressure']==p]) for p in CFG['pressure']}
    atk={(x['team'],x['enemy'],x['pressure'],x['seed']):x for x in rr if x['attribute']=='attack'}
    useful={};cellstats=[]
    for k in ATTR[1:]:
        groups=collections.defaultdict(list)
        for x in rr:
            if x['attribute']!=k:continue
            y=atk[(x['team'],x['enemy'],x['pressure'],x['seed'])]
            groups[(x['team'],x['enemy'],x['pressure'])].append((x['progress']/max(1,y['progress'])-1,x['hp_time_mean']-y['hp_time_mean'],x['win']-y['win']))
        g=[tuple(avg(a[i] for a in z) for i in range(3)) for z in groups.values()]
        useful[k]=sum(x[0]>=.03 or x[1]>=.03 or x[2]>=.03 for x in g)
        cellstats.append(dict(attribute=k,useful=useful[k],cells=len(g),best_progress=max((x[0] for x in g),default=0),best_survival=max((x[1] for x in g),default=0),best_win=max((x[2] for x in g),default=0)))
    for row in cellstats:summary.append(dict(candidate=cand,**row))
    print(cand,'baseline',basestats,'useful',useful,flush=True)
 csv_out('dev6b-summary.csv',summary)
if __name__=='__main__':run()

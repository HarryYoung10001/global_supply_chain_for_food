"""Summaries use paired products, shocks, time windows and cohorts."""
from games import *
def read(pattern):
    fn=lambda p:pd.read_parquet(p) if p.suffix=='.parquet' else pd.read_csv(p,keep_default_na=False)
    return pd.concat([fn(OUT/pattern.format(c)) for c in CROPS],ignore_index=True)
def counts(df):
    out=[]
    for (cat,ob),d in df.groupby(['category','objective']):
        e=d[d.solutions>0]
        out.append(dict(category=cat,objective=ob,total=len(d),pure=len(e),multiple=sum(e.solutions>1),
              no_all=e.no_all.sum(),no_any=e.no_any.sum(),share_all=e.share_all.sum(),share_any=e.share_any.sum(),
              both=sum((e.no_all==True)&(e.share_all==True)),no_unanimous=e.no_unanimous.sum(),
              share_unanimous=e.share_unanimous.sum(),no_improve=e.no_jointgain.sum(),
              joint_strict=sum(e.poolgap>EPS),global_strict=sum(e.premium>EPS),
              avg_g=e.g.mean(),avg_l=e.local.mean(),avg_ineff=e.premium.mean()))
    return pd.DataFrame(out)
def run():
    base=read('games_{}.parquet'); ne=base.query('regime=="NE"')
    out=counts(ne)
    save(out,'conflict.csv')
    print(out.to_string(index=False))
    variants=['main','fine','separate','four','six','weak','geo','late','country','history','frozen','free','pulse','equal','low','high']
    rows=[]
    for name in variants:
        z=base if name=='main' else read('{}_NAME.parquet'.replace('NAME',name))
        z=z.query('regime=="NE"')
        for goal,g in z.groupby('objective'):
            valid=g[g.solutions>0]
            h=valid.merge(ne.query('solutions>0'),on=['case','objective'],suffixes=('','_B'))
            rows.append(dict(variant=name,objective=goal,total=len(g),pure=len(valid),multiple=(valid.solutions>1).sum(),
                no_all=valid.no_all.sum(),no_any=valid.no_any.sum(),share_all=valid.share_all.sum(),
                share_any=valid.share_any.sum(),both=sum((valid.no_all==True)&(valid.share_all==True)),
                paired=len(h),flip_no=(h.no_all!=h.no_all_B).sum(),flip_share=(h.share_all!=h.share_all_B).sum(),
                mean_g=valid.g.mean(),paired_diff_global=(h.g-h.g_B).mean(),paired_diff_local=(h.local-h.local_B).mean()))
    save(rows,'sensitivity.csv')
    print(pd.DataFrame(rows).query("objective=='terminal'")[['variant','pure','no_all','share_all','both','flip_no','flip_share']].to_string(index=False))
    # Compare like with like, never subtract scores defined on different products.
    path=read('paths_{}.csv')
    def join(d,b='NE'):
        return d.merge(d[d.regime==b],on=['case','objective'],suffixes=('','_B'))
    paired=join(path)
    comps=[]
    for (reg,ob),d in paired.groupby(['regime','objective']):
        delta=d.g-d.g_B;dl=d.local-d.local_B
        comps.append(dict(policy=reg,objective=ob,n=len(d),local_better=(dl<-EPS).sum(),
                  global_better=(delta<-EPS).sum(),global_worse=(delta>EPS).sum(),
                  joint_externality=((dl<-EPS)&(delta>EPS)).sum(),average_local=dl.mean(),average_global=delta.mean(),
                  annual_terminal_diff=(d.global_terminal_t-d.global_terminal_t_B).mean(),
                  market_terminal_diff=(d.local_terminal_t-d.local_terminal_t_B).mean()))
    save(comps,'regime_pairs.csv')
    print(pd.DataFrame(comps).query("policy in ['joint','global','limited']").to_string(index=False))
    ts=[]
    for ref in ['share','no']:
        h=join(path,ref).query("regime=='NE'")
        for ob,d in h.groupby('objective'):
            for a,b in [('local','g'),('local_peak','world_peak'),('local_last','world_last')]:
                ts.append(dict(comparison=ref,metric=a,objective=ob,n=len(d),
                      conflict=((d[a]<d[a+'_B']-EPS)&(d[b]>d[b+'_B']+EPS)).sum()))
    save(ts,'time_contrasts.csv')
    f=read('diagnostic_{}.csv')
    f['fine_fail']=pd.to_numeric(f.regret_finer,errors='coerce')>EPS
    f['pure']=f.representative>=0
    f['costly']=f['retry_minus_share']<-EPS
    f['retry_worse']=f['retry_minus_share']>EPS
    s=f.groupby(['objective','category'])[['safe','conflict','pure','fine_fail','contest_at_NE','costly','retry_worse','feasible_global_harm']].sum().reset_index()
    save(s,'structure_check.csv');print(s.to_string(index=False))
    j=read('rolling_{}.csv').merge(path,on=['objective','case','regime'],suffixes=('','_B'))
    j['global_diff']=j.g-j.g_B;j['member_diff']=j.local-j.local_B
    j['lower']=j.global_diff<-EPS;j['higher']=j.global_diff>EPS
    js=j.groupby(['regime','objective']).agg(n=('g','size'),lower=('lower','sum'),higher=('higher','sum'),
                mean_g_diff=('global_diff','mean'),member_diff=('member_diff','mean')).reset_index()
    save(js,'rolling_compare.csv');print(js.to_string(index=False))
    nxt=join(read('next_{}.csv'),'no').query("regime=='NE'").copy()
    nxt['delta']=nxt.harvest_at_025-nxt.harvest_at_025_B;nxt['up']=nxt.delta>1e-6
    nxt['down']=nxt.delta<-1e-6
    ns=nxt.groupby(['crop','objective']).agg(n=('delta','size'),higher=('up','sum'),lower=('down','sum'),
              mean_delta=('delta','mean'),median_delta=('delta','median')).reset_index()
    save(ns,'next_compare.csv');print(ns.to_string(index=False))
    multi=read('multi_{}.parquet').query("regime=='NE'")
    # Compare fixed original countries. Select representative from each solution set.
    z=multi.query('a==2')
    mt=multi.merge(z,on=['case','objective'],suffixes=('','_two'))
    mm=[]
    for (ob,a,order),d in mt.groupby(['objective','a','variant']):
        if a==2:continue
        h=d[(d.solutions>0)&(d.solutions_two>0)]
        delta=h.g-h.g_two;dr=h['original_'+ob]-h['original_'+ob+'_two']
        mm.append(dict(goal=ob,a=a,order=order,N=len(d),pairs=len(h),higher=sum(delta>EPS),lower=sum(delta<-EPS),
            original_conflict=sum((delta>EPS)&(dr<-EPS)),mean_dg=delta.mean(),mean_original=dr.mean()))
    save(mm,'multi_compare.csv');print(pd.DataFrame(mm).to_string(index=False))
    # Construct sensitivity for minimum meaningful physical changes on complete ten-batch totals.
    e=base.query("objective=='terminal' and regime=='NE' and solutions>0")
    impact=[]
    for ref in ['no','share']:
        g=base.query("objective=='terminal' and regime==@ref")
        h=e.merge(g,on='case',suffixes=('','_base'))
        for limit in [0,1,10,100]:
            r=h[(h[ref+'_rep']==True)&(h.terminal_t-h.terminal_t_base>limit)&(h.terminal_local_t_base-h.terminal_local_t>limit)]
            impact.append(dict(ref=ref,n=len(h),threshold=limit,count=len(r)))
    save(impact,'magnitude.csv');print(impact)
    # Require BOTH physical changes to exceed the threshold in EVERY pure equilibrium.
    measures=[]
    layers={c:Layer(c) for c in CROPS}
    for name,table in [('main',base),('fine',read('{}_fine.parquet')),('free',read('{}_free.parquet')),('separate',read('{}_separate.parquet'))]:
        q0=table.query("objective=='terminal'")
        for r in q0.query("regime=='NE' and solutions>0").itertuples():
            l=layers[r.crop]
            pp=[int(z) for z in r.case.split('_')[2:]]
            z0=q0[q0.case==r.case].set_index('regime')
            take=dict(variant=name,crop=r.crop,case=r.case,solutions=r.solutions)
            for ref in ('no','share'):
                take[ref+'_gain_min']=(z0.loc[ref,'local']-r.local_max)*l.V[pp].sum()
                take[ref+'_harm_min']=(r.g_min-z0.loc[ref,'g'])*l.V.sum()
                take[ref+'_threshold']=min(take[ref+'_gain_min'],take[ref+'_harm_min']) if getattr(r,ref+'_all') else 0.
            measures.append(take)
    save(measures,'min_impact.csv')
    d=pd.DataFrame(measures)
    for v,g in d.groupby('variant'):
        print(v,'all pure paired threshold',[(cut,(g.no_threshold>cut).sum(),(g.share_threshold>cut).sum(),
                 (g[['no_threshold','share_threshold']].min(1)>cut).sum()) for cut in [0,1,10,100]])
    # Policy comparison on the same physical endpoint under different national objectives.
    v=path.query('regime=="NE"')
    b=v[v.objective=='terminal']
    sq=[]
    for a in ['raw','prod']:
        h=v[v.objective==a].merge(b,on='case',suffixes=('_from','_to'))
        for indicator in ['global_terminal_t','local_terminal_t','global_raw_t','local_raw_t']:
            dv=h[indicator+'_to']-h[indicator+'_from']
            sq.append(dict(from_goal=a,to_goal='terminal',indicator=indicator,less=sum(dv<-1),more=sum(dv>1),
                           mean=dv.mean(),median=dv.median()))
    save(sq,'change_goal.csv')
if __name__=='__main__': run()


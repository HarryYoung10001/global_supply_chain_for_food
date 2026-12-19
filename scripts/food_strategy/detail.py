"""Reconstruct every main policy path from its orders. No rounding or sparse cutoffs."""
from games import Layer, Market, profiles, propagate, scores, CROPS, T, OUT, OBJ, save
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import json


def export(crop):
    l = Layer(crop).response()
    panel = pd.read_csv(OUT/f"paths_{crop}.csv", keep_default_na=False)
    mix = pd.read_csv(OUT/f"mixed_{crop}.csv").set_index(["case", "objective"])
    pair = pd.read_csv(OUT/f"pairs_{crop}.csv", keep_default_na=False).set_index("case")
    save(dict(iso=l.codes, area_id=np.arange(l.N), raw=l.u, terminal=l.V,
              **{f"output_{s}": l.Y[k] for k,s in enumerate(l.chain)}), f"bases_{crop}.csv")
    groups, blocks, order_blocks = [], [], []
    N, n, writer = l.N, 0, None
    ids = np.tile(np.arange(N, dtype=np.int16), T)
    batches = np.repeat(np.arange(1,T+1, dtype=np.int8), N)
    def flush():
        nonlocal writer
        tab = pa.Table.from_pandas(pd.concat(blocks,ignore_index=True), preserve_index=False)
        if writer is None:
            writer = pq.ParquetWriter(OUT/f"regions_{crop}.parquet", tab.schema, compression="zstd")
        writer.write_table(tab)
        blocks.clear()

    for case, cases in panel.groupby("case", sort=False):
        r = pair.loc[case]
        m = Market(l,r.s,[r.i,r.j],r.x)
        shape, _, req, _, _ = profiles(m,3,2)
        first,_,(lost,filled,sold) = m.first(req)
        # A second check of the continuation: use actual minimum feasible carryover.
        g2,dis2,fill2 = m.clear(m.auto[None])
        later,end2,sale2 = m.batch(g2,np.array([m.H*.5]))
        mapping = {}
        for row in cases.itertuples():
            rep = int(row.rep)
            key = (rep, row.objective if rep<0 else "")
            if key not in mapping:
                if rep<0:
                    mm = mix.loc[(case,row.objective)]
                    wt = np.r_[np.outer(json.loads(mm.A_mix),json.loads(mm.B_mix)).ravel(),0.,0.]
                    assert abs(wt.sum()-1)<1e-10 and min(wt)>=0
                else:
                    wt = (np.arange(len(first))==rep).astype(float)
                def stack(a,b):
                    return np.concatenate([np.tensordot(wt,a,axes=(0,0))[None],np.repeat(b,T-1,0)],axis=0)
                raw = stack(first,later)
                displaced, sale = stack(lost,dis2), stack(sold,sale2)
                orders, bought = stack(req,m.auto[None]), stack(filled,fill2)
                actual = np.zeros_like(raw)
                actual[:,m.p] = bought.sum(1)
                blocked = np.zeros_like(raw)
                blocked[:,m.p] = m.d
                stock = np.zeros_like(raw)
                stock[:,m.s] = (m.H-sale.sum(1)).cumsum()
                np.testing.assert_allclose(blocked+displaced-sale-actual,raw,atol=2e-7)
                np.testing.assert_allclose(raw.sum(1).cumsum(), stock.sum(1),atol=2e-6)
                np.testing.assert_allclose(displaced.sum(1), actual.sum(1), atol=1e-6)
                assert np.all(actual<=blocked+1e-6)
                assert np.all(bought<=orders[:,m.active]+1e-6)
                out = propagate(l,raw)
                n+=1
                mapping[key] = (n,scores(l,raw,out,m.p).mean(0),scores(l,raw,out).mean(0),
                                raw.sum()/T,out[:,-1].sum()/T)
                cols = dict(raw_gap=raw,blocked=blocked,received=actual,displaced=displaced,
                            resale=sale,stock=stock,terminal_gap=out[:,-1],
                            **{f"loss_{s}":out[:,k] for k,s in enumerate(l.chain)})
                blocks.append(pd.DataFrame(dict(path_id=np.int32(n),t=batches,area_id=ids,
                                          **{k:v.ravel()/T for k,v in cols.items()})))
                tt,ss,bb = np.where(orders[:2,m.active]>0)
                if len(tt):
                    order_blocks.append(pd.DataFrame(dict(path_id=np.int32(n),t=(tt+1).astype(np.int8),
                         seller_id=m.active[ss].astype(np.int16),buyer_id=m.p[bb].astype(np.int16),
                         request=orders[tt,m.active[ss],bb]/T,delivery=bought[tt,ss,bb]/T,
                         budget=m.b[m.active[ss]]/T,route=m.routes[m.active[ss],bb]/T)))
                if len(blocks)>=96: flush()
            num,loc,glob,raw_t,term_t = mapping[key]
            idx=OBJ.index(row.objective)
            np.testing.assert_allclose([row.local,row.g],[loc[idx],glob[idx]],rtol=1e-10,atol=1e-12)
            np.testing.assert_allclose([row.global_raw_t,row.global_terminal_t],[raw_t,term_t],atol=1e-6)
            groups.append(dict(case=case,objective=row.objective,regime=row.regime,path_id=num,
                              rep=rep, source=r.source,A=r.A,B=r.B,shared=r.shared,
                              first_block_t=m.H/T, total_block_t=m.H))
    if blocks: flush()
    writer.close()
    save(groups,f"map_{crop}.csv")
    save(pd.concat(order_blocks,ignore_index=True),f"trades_{crop}.parquet")
    assert pq.read_metadata(OUT/f"regions_{crop}.parquet").num_rows==n*N*T
    print(crop, len(groups), "policies", n, "paths", n*N*T, "area-batches", flush=True)
    return panel


def stress(data):
    rows = []
    for (crop,ob,reg), g in data.groupby(["crop","objective","regime"]):
        for field in ("g","local"):
            h = g.sort_values(field,ascending=False)
            # Equal scenario weights, include a fraction of the boundary observation if needed.
            mass = .05*len(g)
            weights = np.clip(mass-np.arange(len(g)),0,1)
            rows.append(dict(crop=crop,objective=ob,regime=reg,scope=field,n=len(g),
                        mean=g[field].mean(),median=g[field].median(),p95=g[field].quantile(.95),
                        worst=h[field].iloc[0],case=h.case.iloc[0],
                        worst5_mean=np.average(h[field],weights=weights)))
    save(rows,"tails.csv")


def multi():
    tables=[]
    for crop in CROPS:
        m=pd.read_parquet(OUT/f"multi_{crop}.parquet")
        # Denominators stay fixed for ALL four affected countries. Rebuild regional subgroups
        # so that the weights of other countries are never inferred by subtracting rates.
        l=Layer(crop).response()
        order=pd.read_csv(OUT/f"multi_sample_{crop}.csv").set_index("case")["order"]
        lookup=dict(zip(l.codes,range(l.N)))
        for (case,a,variant),g in m.groupby(["case","a","variant"]):
            p=[lookup[x] for x in order[case].split("|")]
            if variant=="reverse": p=p[:2]+p[2:][::-1]
            mkt=Market(l,g.source_id.iloc[0],p,g.x_id.iloc[0])
            _,_,req,_,_=profiles(mkt,2,a)
            first,nxt,_=mkt.path(req)
            from games import aggregate
            d,o=aggregate(l,first,nxt)
            assert np.allclose(g.shock_t,mkt.H)
            rest=np.setdiff1d(np.arange(l.N),p)
            scope={"original":p[:2],"other_hit":p[2:],"hit":p,"active":p[:a],
                   "not_active":np.setdiff1d(np.arange(l.N),p[:a]),"outside":rest,"world":None}
            vals={s:scores(l,d,o,who) for s,who in scope.items()}
            for row in g.itertuples():
                entry=dict(case=case,a=a,variant=variant,players=row.players,objective=row.objective,
                           regime=row.regime,solutions=row.solutions,first_block_t=mkt.H/T,total_block_t=mkt.H)
                if row.solutions:
                    j=OBJ.index(row.objective)
                    for s,z in vals.items():entry[s]=z[int(row.rep),j]
                    assert abs(entry["world"]-row.g)<1e-12 and abs(entry["active"]-row.local)<1e-12
                tables.append(entry)
    save(tables,"multi_groups.csv")


if __name__=="__main__":
    stress(pd.concat([export(c) for c in CROPS],ignore_index=True))
    multi()


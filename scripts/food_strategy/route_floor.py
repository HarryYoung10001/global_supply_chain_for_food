"""Exploratory negative controls: require a minimum existing buyer link to expand it.

Do not trim the matrix, displacement pools, domestic uses, or the original source's
resale routes. When there is no overlap, the focal coordinate is forced to zero.
"""
from games import Layer, Market, CROPS, OUT, records, save, proportional
import pandas as pd
import numpy as np


def examine(crop):
    l=Layer(crop).response()
    pairs=pd.read_csv(OUT/f"pairs_{crop}.csv",keep_default_na=False)
    df=pairs[(pairs.category!="missing_stage") & ~pairs["sample"]].copy()
    s,i,j=[df[k].to_numpy() for k in ("s","i","j")]
    a,b=l.q[:,i],l.q[:,j]
    pool=.1*np.maximum(0,l.exports[:,None]-a-b)*(np.arange(l.N)[:,None]!=s)
    results=[]
    for floor in (0,100,1000,10000):
        u=np.minimum(a*.1*(a>=floor),pool)
        v=np.minimum(b*.1*(b>=floor),pool)
        feasible=(u.sum(0)>=.05*.2*l.q[s,i])&(v.sum(0)>=.05*.2*l.q[s,j])
        disconnected=~((u>1e-9)&(v>1e-9)).any(0)
        use=feasible&disconnected
        df[f'eligible_{floor}']=feasible
        df[f'disjoint_{floor}']=use
        print(crop,floor,int(feasible.sum()),int(use.sum()),flush=True)
        for r in df[use].itertuples():
            p=[r.i,r.j]
            # Market constructor needs an existing alternative, then the origin is used
            # as a dummy zero-capacity coordinate for both buyers.
            seed=int(np.flatnonzero((l.q[:,r.i]>=floor)&(np.arange(l.N)!=r.s)&(l.q[:,r.i]>0))[0])
            m=Market(l,r.s,p,seed)
            m.routes[l.q[:,p]<floor]=0.
            m.cap=np.minimum(m.b[:,None],m.routes)
            m.cap[m.cap<=1.e-9]=0.
            assert not (m.cap>0).all(1).any()
            m.x=m.s
            m.active=np.flatnonzero(m.routes.sum(1)>0)
            m.auto=np.stack([proportional(c,w,h) for c,w,h in zip(m.cap.T,l.q[:,p].T,m.d)],1)
            m.local=np.stack([proportional(c,w,h) for c,w,h in zip(m.routes.T,l.q[:,p].T,m.d)],1)
            meta=dict(case=r.case,crop=crop,category=r.category,source=r.source,floor=floor)
            sub=records(l,m,meta,variant="disjoint")
            for row in sub:
                assert row["profiles"]==9
                if row["solutions"]: assert not any(float(x) for x in row["order_X"].split("|"))
            results+=sub
    return pd.DataFrame(results),df


if __name__=="__main__":
    vals,elig=zip(*(examine(c) for c in CROPS))
    data=pd.concat(vals,ignore_index=True)
    candidates=pd.concat(elig,ignore_index=True)
    save(data,"floor_games.parquet")
    save(candidates,"floor_pairs.csv")
    stats=[]
    for crop,group in candidates.groupby("crop"):
        for floor in (0,100,1000,10000):
            g=data[(data.crop==crop)&(data.floor==floor)&(data.regime=="NE")]
            for obj in ("raw","prod","terminal"):
                z=g[g.objective==obj]
                h=z[z.solutions>0]
                assert len(z)==group[f'disjoint_{floor}'].sum()
                stats.append(dict(crop=crop,floor=floor,objective=obj,
                                  eligible=group[f'eligible_{floor}'].sum(),disjoint=len(z),pure=len(h),
                                  no_all=h.no_all.sum(),share_all=h.share_all.sum()))
    s=pd.DataFrame(stats)
    save(s,"floor_summary.csv")
    print(s[s.objective=="terminal"].to_string(index=False))


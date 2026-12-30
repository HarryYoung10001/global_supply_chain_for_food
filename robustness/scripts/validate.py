"""Check published aggregates against local output files without loading FABIO."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from buffer import _selection

PROJECT = Path(__file__).resolve().parents[1]
OUT = PROJECT / "results"


def read(stem):
    return pd.read_csv(OUT/(stem+".csv"))


def main():
    annual = read("annual").query("spec == 'tonnes'")
    assert list(annual.year) == list(range(2010, 2024))
    # Annual global retention differs from the equally weighted within-product ratios.
    retention = 1 - .2 * annual[["A","B1","F"]].mul(annual.covered, axis=0)
    np.testing.assert_allclose(retention.mean(), [.8212,.8067,.8055], atol=5e-5, rtol=0)
    assert round(100*(retention.A-retention.F).mean(),2) == 1.56
    assert (annual.missing_b1 <= annual.border_bound+1e-10).all()
    assert annual.border_bound.max() < .0067
    meta = read("coverage")
    assert meta.foreign_edges.sum() == 3444013
    raw = pd.read_parquet(OUT/"nodes.parquet").query("spec=='tonnes'")
    assert len(raw)==68404 and raw["product"].nunique()==54
    assert np.allclose(raw["T"]+raw.P-raw.D,raw.A,atol=1e-6,rtol=1e-10)
    assert np.allclose((raw.B1-raw.A).sum()/(raw.F-raw.A).sum(), .928683, atol=1e-6)
    df = read("node_stress")
    g = df[(df.spec == "tonnes") & (df.budget == "10pct")]
    assert (len(g), g.n.sum(), g["product"].nunique()) == (722,47914,52)
    assert (g.level_A<.95).sum()==259 and (g.capture_A<.95).sum()==34
    assert g.loc[g.capture_A<.95,"product"].nunique()==4
    assert ((g.level_A<.95)&(g.capture_A>=.95)).sum()==225
    assert g.capture_B1.min()>.9717
    # Top-k regret never exceeds the mixed loss on newly selected sources.
    eligible = raw[(raw.origin!="ROW")&(raw.q>=10000)]
    count=0
    for key,z in eligible.groupby(["year","product"]):
        if len(z)<10 or z.F.sum()<=0:
            continue
        k=(len(z)+9)//10
        f=z.F.to_numpy()
        a=z.A.to_numpy()
        w=_selection(f,k)-_selection(a,k)
        regret=w@f
        assert -1e-5<=regret<=np.maximum(w,0)@(f-a)+1e-5
        count+=1
    assert count==len(g)
    tbl=read("structure").merge(g,on=["year","product","group","n"],validate="one_to_one")
    assert len(tbl)==len(g)
    np.testing.assert_allclose(
        tbl[["intermediate","traded"]].quantile([.25,.50,.75]),
        [[.0027,.0602],[.2460,.1232],[.7623,.2320]], atol=5e-5, rtol=0)
    np.testing.assert_allclose(tbl.omitted,1-tbl.level_A,atol=1e-10)
    bins=pd.cut(tbl.intermediate,[-.001,.1,.5,.9,1.001])
    tab=tbl.groupby(bins,observed=True)
    assert tab.size().tolist()==[295,189,112,126]
    np.testing.assert_allclose(tab.omitted.mean(),[.00088,.033902,.193594,.325304],atol=1e-6)
    rho=tbl.intermediate.corr(tbl.omitted,method="spearman")
    assert round(rho,3)==.957
    assert (tbl.intermediate > .5).sum()==238
    assert ((tbl.intermediate > .5) & (tbl.omitted > .05)).sum()==225
    screen=read("omission_screen")
    cert=screen[screen.method=="one_border_lower_bound"]
    assert len(cert)==20 and (cert.false_positives==0).all()
    assert (cert.hits+cert.misses==cert.above).all()
    hits=cert.query("spec=='tonnes'").sort_values("threshold").hits
    assert hits.tolist()==[356,257,205,124]
    bound=read("omission_bounds").query("spec=='tonnes'").merge(
        g, on=["year","product"], validate="one_to_one")
    assert len(bound)==len(g)
    np.testing.assert_allclose(bound.lower_bound,1-bound.level_A/bound.level_B1,atol=1e-10)
    missed=bound[(bound.lower_bound<=.05)&(bound.level_A<.95)]
    assert set(zip(missed.year,missed["product"]))=={(2011,"c005"),(2022,"c018")}
    # Fixed stock of ranking candidates in each candidate pool across the 16 scenarios.
    b=read("edge_stress")
    assert len(b)==597*16 and (b.groupby(["year","product"]).size()==16).all()
    assert b.groupby(["year","product"]).n.nunique().max()==1
    np.testing.assert_allclose(b.loc[b["lambda"]==0,"capture_cut"],1)
    # Equal reserve-to-severity ratios give identical normalized realized losses and rankings.
    for _,d in b.groupby((b["lambda"]/b.delta).round(8)):
        if len(d)<=597:
            continue
        w=d.assign(unit=d.sum_loss_t/d.delta)
        stats=w.groupby(["year","product"])[["unit","capture_P","capture_q","capture_T"]]
        np.testing.assert_allclose(stats.max(),stats.min(),rtol=1e-9,atol=1e-5,equal_nan=True)
    edges=b[(b["lambda"]==.1)&(b.delta==.2)]
    assert (edges.n.sum(), edges["product"].nunique())==(92938,46)
    assert round(edges.capture_cut.mean(),4)==.8851
    assert round(edges.capture_q.mean(),4)==.9816
    assert round(edges.capture_P.mean(),4)==.9942
    # Separately check a route sum, the affected count and a threshold using detailed scores.
    routes=pd.read_parquet(OUT/"routes.parquet")
    v=routes.merge(edges[["year","product"]],on=["year","product"],validate="many_to_one")
    for side, count, quartiles in [("destination",26049,[1,2,4]),("origin",14449,[1,2,7])]:
        degrees = v.groupby(["year","product",side]).size()
        assert len(degrees) == count
        np.testing.assert_array_equal(degrees.quantile([.25,.5,.75]),quartiles)
    fraction=np.maximum(0,.2-.1*v.alt_ratio)
    assert (fraction>1e-12).sum()==edges.n_unbuffered.sum()==21737
    assert np.array_equal(fraction>1e-12,(1/(1+v.alt_ratio))>1/3+1e-12)
    assert ((fraction>1e-12)&(v.F>0)).sum()==edges.n_affected.sum()
    np.testing.assert_allclose((fraction*v.F).sum(),edges.sum_loss_t.sum(),rtol=1e-10)
    curves=read("robustness_curves")
    assert (curves.R_full>=curves.R_worst-1e-9).all()
    assert (curves.R_predicted.fillna(1)>=curves.R_full-1e-9).all()
    assert curves.R_full.between(0,1).all()
    assert curves.groupby(["year","model"]).R_full.diff().max()<1e-9
    files=[*sorted(OUT.glob("*.csv")),*sorted(OUT.glob("*.parquet"))]
    for f in [OUT/"nodes.parquet",OUT/"routes.parquet"]:
        assert f in files
    hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    (OUT/"sha256.json").write_text(json.dumps(hashes,indent=2)+"\n",encoding="utf-8")
    print("Validated 14 years, 722 node pools, 597 route pools, all severity ratios and bounds.")


if __name__=="__main__":
    main()

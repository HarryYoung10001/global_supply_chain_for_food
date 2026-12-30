"""Structural correlates, attack curves, and tie/threshold checks. Read only after run.py + metrics.py."""
import os
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import pandas as pd
from network import OUT, PRIMARY, U_COUNTRY, COUNTRY, Year, YEARS, load_tables, MODELS
from buffer import _selection


def features():
    tabs = load_tables()
    frames = []
    for year in YEARS:
        y = Year(year, tabs)
        a = y.U.tocoo()
        keep = y.active[a.col]
        foreign = U_COUNTRY[a.col] != COUNTRY[a.row]
        def mass(ok):
            return np.bincount(a.row[ok],weights=a.data[ok],minlength=len(PRIMARY))[PRIMARY]
        frame = pd.DataFrame(dict(year=year, origin=y.iso[COUNTRY[PRIMARY]],
             product=np.tile(y.codes[:62],len(y.iso)), direct=y.f[PRIMARY],
             exported=(y.f-y.dom)[PRIMARY], processing=mass(keep),
             foreign_processing=mass(keep & foreign)))
        frames.append(frame)
    return pd.concat(frames,ignore_index=True)


def structural(n):
    n = n.merge(features(),on=["year","product","origin"],how="left",validate="one_to_one")
    assert n.direct.notna().all()
    np.testing.assert_allclose(n.direct,n["T"])
    eligible = n[(n.origin!="ROW") & (n.q>=10000)].copy()
    agg = eligible.groupby(["year","product","group"])
    g = agg[["direct","exported","processing","foreign_processing","A","B1","F"]].sum()
    g["n"] = agg.size()
    g = g[(g.n>=10)&(g.F>0)].reset_index()
    # These predictors use only the first allocation, no downstream response kernel.
    volume = g.direct + g.processing
    g["intermediate"] = g.processing/volume
    g["traded"] = (g.exported+g.foreign_processing)/volume
    g["foreign_input"] = g.foreign_processing/volume
    g["product_of_shares"] = g.traded*g.intermediate
    g["omitted"] = 1-g.A/g.F
    g["tail"] = 1-g.B1/g.F
    cols = ["year","product","group","n","intermediate","traded","foreign_input",
            "product_of_shares","omitted","tail"]
    g = g[cols]
    g.to_csv(OUT/"structure.csv",index=False)
    features_list = cols[4:-2]
    metrics = []
    def corr(z):
        return z[features_list+["omitted"]].corr(method="spearman").omitted[features_list].to_dict()
    for y,d in g.groupby("year"):
        metrics.append(dict(sample=str(y),**corr(d)))
    metrics.append(dict(sample="all",**corr(g)))
    metrics.append(dict(sample="product_means",**corr(g.groupby("product").mean(numeric_only=True))))
    changes = g.sort_values(["product","year"]).groupby("product")[features_list+["omitted","tail"]].diff()
    metrics.append(dict(sample="annual_changes", **corr(changes)))
    pd.DataFrame(metrics).to_csv(OUT/"structural_correlations.csv",index=False)
    print(pd.DataFrame(metrics).round(4).to_string(index=False))


def omission_screen():
    """Compare a first-allocation heuristic and a provable one-crossing lower bound."""
    structural = pd.read_csv(OUT/"structure.csv")
    main = pd.read_csv(OUT/"node_stress.csv").query("budget=='10pct'")
    w = main.merge(structural[["year", "product", "intermediate"]],
                   on=["year", "product"], validate="many_to_one", how="left")
    assert w.intermediate.notna().all()
    assert (w.level_B1 > 0).all()
    w["lower_bound"] = (1 - w.level_A / w.level_B1).clip(lower=0)
    w["omitted"] = (1 - w.level_A).clip(lower=0)
    assert (w.lower_bound <= w.omitted + 1e-10).all()
    w[["spec", "year", "product", "intermediate", "lower_bound", "omitted"]].to_csv(
        OUT/"omission_bounds.csv", index=False)
    rows = []
    for spec, sub in w.groupby("spec"):
        for threshold in (.01, .05, .10, .20):
            actual = sub.omitted > threshold
            for method, flag in [("first_use_over_half", sub.intermediate > .5),
                                 ("one_border_lower_bound", sub.lower_bound > threshold)]:
                rows.append(dict(spec=spec, threshold=threshold, method=method, groups=len(sub),
                                 above=actual.sum(), flagged=flag.sum(), hits=(flag & actual).sum(),
                                 misses=(~flag & actual).sum(), false_positives=(flag & ~actual).sum()))
    pd.DataFrame(rows).to_csv(OUT/"omission_screen.csv", index=False)


def curves(n):
    # Same set of eligible origins in every model. Only these simultaneous
    # PRIMARY-source attacks are additive; spare capacity is not pooled here.
    totals = pd.read_csv(OUT/"coverage.csv").set_index("year")
    result=[]
    for year,z in n[(n.origin!="ROW") & (n.q>=10000)].groupby("year"):
        full=z.F.to_numpy()
        base=totals.loc[year,"food_t"]
        for portion in (.001,.005,.01,.025,.05,.1,.2,.5,1.):
            k=int(np.ceil(portion*len(z)))
            optimum=np.sort(full)[-k:].sum()
            for model in ("T","P","A","Pplus","B1","F","q","random"):
                if model=="random":
                    w=np.full(len(z),k/len(z))
                else:
                    w=_selection(z[model].to_numpy(),k)
                prediction=np.nan if model in ("random","q") else w@z[model].to_numpy()
                realized=w@full
                assert realized <= optimum+1e-4
                result.append(dict(year=year,budget=portion,model=model,n=len(z),k=k,
                    R_predicted=1-.2*prediction/base,R_full=1-.2*realized/base,
                    R_worst=1-.2*optimum/base,capture=realized/optimum))
    curves=pd.DataFrame(result)
    curves.to_csv(OUT/"robustness_curves.csv",index=False)
    print(curves[curves.budget==.1].groupby("model")[["R_predicted","R_full","capture"]].mean())


def threshold_controls(g):
    # Verify level/rank gaps in groups with nonzero single-layer signals and after excluding ties.
    rows=[]
    for floor in [0,10000,100000]:
        for (y,p),v in g[(g.origin!="ROW")&(g.q>=floor)].groupby(["year","product"]):
            if len(v)<10 or v.F.sum()<=0:continue
            k=(len(v)+9)//10
            f=v.F.to_numpy()
            opt=np.sort(f)[-k:].sum()
            row=dict(year=y,product=p,floor=floor,n=len(v))
            for model in ["T","P","A","B1","q"]:
                sc=v[model].to_numpy()
                weights=_selection(sc,k)
                row[model+"_capture"]=weights@f/opt
                row[model+"_tied"]=int(np.any((weights>0)&(weights<1)))
                if model!="q":
                    row[model+"_level"]=sc.sum()/f.sum()
            rows.append(row)
    pd.DataFrame(rows).to_csv(OUT/"thresholds.csv",index=False)


if __name__=="__main__":
    v=pd.read_parquet(OUT/"nodes.parquet").query("spec=='tonnes'")
    curves(v)
    threshold_controls(v)
    structural(v)
    omission_screen()

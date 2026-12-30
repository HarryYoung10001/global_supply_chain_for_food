"""Aggregate model-internal errors by year and primary commodity. No product selection by outcome."""
import numpy as np
import pandas as pd
from network import OUT, MODELS
from buffer import _selection

RANKING = ["q","T","P","A","Pplus","H1","H2","B1","B2","F"]
SCORE = list(MODELS)
CAP = ["capture_"+k for k in RANKING]
LEVEL = ["level_"+k for k in SCORE]


def capture(x, full, k):
    w = _selection(x, k)
    return float(w @ full)


def compare(group, k, per_tonne):
    # Within a product-year, choose k origins under each representation.
    # Universal baseline is the same final food vector, also for restricted paths.
    scores = group[RANKING].to_numpy()
    if per_tonne:
        scores = scores / scores[:, :1] * 2000
    f = scores[:, -1]
    best = np.sort(f)[-k:].sum()
    out = dict(n=len(f), k=k, optimum=best, group_loss=f.sum())
    for i, name in enumerate(RANKING):
        out["capture_"+name] = capture(scores[:, i],f,k) / best
    out["random"] = np.mean(f)*k/best
    assert min(out[x] for x in CAP) >= 0 and max(out[x] for x in CAP) <= 1 + 1e-9
    return out


def panel(data):
    rows, examples = [], []
    common = data[(data.q>=1e4) & (data.origin!="ROW")]
    for (spec,year,product), g in common.groupby(["spec","year","product"], sort=False):
        if len(g)<10 or g.F.sum() <= 0:
            continue
        n = len(g)
        key = dict(spec=spec, year=year, product=product, group=g.group.iloc[0])
        score = g[SCORE].sum()
        levels = {"level_"+name: score[name]/score.F for name in SCORE}
        # Shock loads in tonnes correspond to a 100% cut, except unit scenarios.
        row = dict(**key, **levels, **compare(g, (n+9)//10, False), budget="10pct")
        rows.append(row)
        if spec != "tonnes":
            continue
        for k, label, flat in [(1,'single',False),((n+4)//5,'20pct',False),
                               ((n+9)//10,'equal_2000t',True)]:
            rows.append(dict(**key, **compare(g,k,flat), budget=label))
        # One comparison per product-year where the best A and F differ and A has no top tie.
        p = g.nlargest(2, "A")
        if p.A.iloc[0] <= p.A.iloc[1]+1e-7:
            continue
        winner = g.nlargest(1, "F").iloc[0]
        other = p.iloc[0]
        if winner.F > other.F+1e-7:
            case = dict(**key, fraction_missed=1-other.F/winner.F)
            for name, i in [("A",other),("F",winner)]:
                case[name+"_origin"] = i.origin
                for m in SCORE:
                    case[name+"_"+m] = i[m]*.2
            case["absolute_gap"] = .2*(winner.F-other.F)
            examples.append(case)
    return pd.DataFrame(rows), pd.DataFrame(examples)


def summarize(out=OUT):
    nodes = pd.read_parquet(out/"nodes.parquet")
    meta = pd.read_csv(out/"coverage.csv")
    raw = nodes[nodes.spec=="tonnes"]
    assert len(raw) == len(raw.drop_duplicates(["year","product","origin"]))
    assert (nodes[SCORE].min()>=0).all()
    assert set(nodes.year)==set(meta.year)
    by_year = nodes.groupby(["spec","year"])[SCORE].sum().reset_index().merge(
        meta[["year","food_t","border_bound"]],on="year")
    by_year["covered"] = by_year.F/by_year.food_t
    # A posteriori total gap and worst-case bound at the one-crossing boundary.
    by_year.loc[by_year.spec!="tonnes","border_bound"] = np.nan
    by_year["missing_b1"] = (by_year.F-by_year.B1)/by_year.food_t
    by_year["mixed_recaptured"] = (by_year.B1-by_year.A)/(by_year.F-by_year.A)
    denom = by_year.F.copy()
    for name in SCORE:
        by_year[name] /= denom
    by_year.to_csv(out/"annual.csv", index=False)
    by_prod = raw.groupby(["group","product"])[SCORE].sum()
    by_prod["n"] = raw.groupby(["group","product"]).size()
    by_prod["weight"] = by_prod.F/by_prod.F.sum()
    by_prod[SCORE] = by_prod[SCORE].div(by_prod.F,axis=0)
    by_prod.reset_index().to_csv(out/"by_product.csv", index=False)
    cases, examples = panel(nodes)
    cases.to_csv(out/"node_stress.csv",index=False)
    examples.sort_values("absolute_gap",ascending=False).to_csv(out/"case_candidates.csv",index=False)
    results = []
    for (spec, budget), sub in cases.groupby(["spec","budget"]):
        for model in RANKING:
            v = sub["capture_"+model]
            res = dict(spec=spec, budget=budget, model=model, groups=len(sub),
                       products=sub["product"].nunique(), n=sub.n.sum(),
                       mean_capture=v.mean(), p10_capture=v.quantile(.1),
                       weighted_capture=np.average(v,weights=sub.optimum),
                       below95=(v<.95-1e-10).sum(), mean_random=sub.random.mean())
            if model!="q" and budget=="10pct":
                level = sub["level_"+model]
                pooled = nodes[nodes.spec==spec]
                res.update(macro_coverage=level.mean(), pooled_coverage=pooled[model].sum()/pooled.F.sum(),
                           min_coverage=level.min(), below95_level=(level<.95-1e-10).sum())
            results.append(res)
    summary = pd.DataFrame(results)
    summary.to_csv(out/"node_summary.csv",index=False)
    edge = pd.read_csv(out/"edge_stress.csv")
    # The ranking by raw unbuffered quantity is invariant only at lambda = 0.
    rows = []
    for (reserve,cut), g in edge.groupby(["lambda","delta"]):
        ok = g.top_loss_t > 0
        z = g.loc[ok]
        w = z.top_loss_t
        rows.append(dict(reserve=reserve, cut=cut, groups=len(g), nonzero=ok.sum(),
                         n=g.n.sum(), affected=g.n_affected.sum(), loss=g.sum_loss_t.sum(),
                         max_sum=g.top_loss_t.sum(), remaining_vs_unbuffered=g.remaining_F.mean(),
                         **{col:z[col].mean() for col in ["capture_T","capture_P","capture_q",
                                                          "capture_volume","capture_cut","overlap_cut"]},
                         weighted_capture_cut=np.average(z.capture_cut,weights=w),
                         cut_below95=(z.capture_cut<.95-1e-10).sum()))
    pd.DataFrame(rows).to_csv(out/"edge_summary.csv",index=False)
    print(summary.query("spec=='tonnes' and budget=='10pct'").round(5).to_string(index=False))
    print("Annual bounds vs. actual omitted share")
    print(by_year.query("spec=='tonnes'")[["year","border_bound","missing_b1","mixed_recaptured"]].round(6))


if __name__ == "__main__":
    summarize()

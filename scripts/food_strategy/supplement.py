"""Offline audit of policy windows and Food Balance Sheet end uses.

Run python -B scripts/food_strategy/supplement.py from the repository root.
No model fitting, new downloads, or edits to the original study.
"""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / "outputs/food_robustness/integrated"
PANEL = OLD.parent / "bounded_shocks/eurostat/panel.csv"
OUT = ROOT / "outputs/food_strategy"
EVENT = ["crop", "year", "sources"]
KEY = EVENT + ["country"]
METHODS = ["dependence", "network", "adjusted"]
ITEMS = {"raw": dict(maize=2514, soy=2555, wheat=2511, rice=2807),
         "terminal": dict(maize=2734, soy=2733)}
ENDPOINTS = {"raw": "food", "terminal": "meat_food"}
METRICS = {"supply": 5301, "food": 5142, "percap": 645}
MONTHLY = ["maize_world_t", "maize_ua_t", "poultry_t"]


def save(df, name):
    df.to_csv(OUT / f"supp_{name}.csv", index=False, encoding="utf-8-sig")


def inputs():
    hashes = json.loads((OLD / "manifest.json").read_text(encoding="utf8"))["sha256"]
    files = ["FBS.parquet", "FBS_Elements.csv", "FBS_Flags.csv", "event_scores.csv",
             "validation.parquet", "policy_sources.csv", "monthly_cases.csv",
             "monthly_stats.csv", "paper.md"]
    data = []
    for f in [OLD / x for x in files] + [PANEL]:
        rel = f.relative_to(ROOT).as_posix()
        digest = sha256(f.read_bytes()).hexdigest()
        if f != PANEL:
            assert hashes[rel] == digest, rel
        data.append(dict(path=rel, sha256=digest, old_manifest=rel in hashes))
    return pd.DataFrame(data)


def policy():
    src = pd.read_csv(OLD / "policy_sources.csv")
    assert len(src) == 3 and src.status.eq(200).all()
    assert src.url.nunique() == src["hash"].nunique() == 1
    windows = {"2022-03": "February 2022", "2022-06": "In May 2022",
               "2023-08": "July 2023 Russia terminates"}
    for phrase in windows.values():
        assert src.excerpt.str.contains(phrase, regex=False).sum() == 1
    panel = pd.read_csv(PANEL)
    panel["month"] = pd.PeriodIndex(panel.month, freq="M")
    panel = panel.set_index(["country", "month"], verify_integrity=True)[MONTHLY]
    area = panel.index.levels[0]
    assert len(area) == 27 and len(panel) == len(area)*156
    assert panel.maize_world_t.notna().all()

    def totals(start, periods):
        months = pd.period_range(start, periods=periods, freq="M")
        values = panel.reindex(pd.MultiIndex.from_product([area, months]))
        return values.groupby(level=0).sum(min_count=periods)

    parts = []
    for window in windows:
        start = pd.Period(window, freq="M")
        prior = totals(start-12, 12)
        for lag in (0, 3, 6):
            date = start + lag
            obs = totals(date, 3)
            baseline = np.median([totals(date-12*i, 3).values for i in (1, 2, 3)], axis=0)
            g = obs.copy()
            g["window"], g["lag"] = window, lag
            g["start"], g["end"] = str(date), str(date+2)
            g["exposure"] = prior.maize_ua_t / prior.maize_world_t
            g["ua_months"] = panel.loc[panel.index.get_level_values(1).isin(
                pd.period_range(start-12, periods=12, freq="M"))].maize_ua_t.groupby(level=0).count()
            for j, var in enumerate(MONTHLY):
                ref = baseline[:, j]
                g[var+"_base"] = ref
                g[var+"_change"] = obs[var] / np.where(ref > 0, ref, np.nan) - 1
            g["all_three"] = g[[v+"_change" for v in MONTHLY]].notna().all(axis=1)
            parts.append(g.reset_index())
    monthly = pd.concat(parts, ignore_index=True)
    idx = ["window", "lag", "country"]
    archive = pd.read_csv(OLD/"monthly_cases.csv")
    current = monthly[archive.columns].set_index(idx).sort_index()
    pd.testing.assert_frame_equal(current, archive.set_index(idx).sort_index(),
                                  check_exact=False, rtol=1e-10, atol=1e-10)
    results = []
    for (w, lag), g in monthly.groupby(["window", "lag"]):
        for var in MONTHLY:
            k = var + "_change"
            sample = g.dropna(subset=[k, "exposure"])
            shared = g[g.all_three]
            results.append(dict(window=w, lag=lag, start=g.start.iat[0], end=g.end.iat[0],
                variable=var, n=g[k].count(), median=g[k].median(),
                n_paired=len(sample), rho=sample.exposure.rank().corr((-sample[k]).rank()),
                n_common=len(shared), common_median=shared[k].median(),
                n_common_exposure=shared.exposure.count(), countries="|".join(shared.country),
                smallest_positive_base_t=g.loc[g[k].notna(), var+"_base"].min()))
    stats = pd.DataFrame(results)
    archive = pd.read_csv(OLD/"monthly_stats.csv")
    pd.testing.assert_frame_equal(stats[archive.columns], archive, check_exact=False,
                                  rtol=1e-10, atol=1e-10)
    return monthly, stats


def annual():
    val = pd.read_parquet(OLD / "validation.parquet")
    val = val[val.threshold == .15]
    f = pd.read_parquet(OLD / "FBS.parquet")
    idx = ["Item Code", "Element Code", "Area Code"]
    f[idx] = f[idx].astype(int)
    bal = f.set_index(idx, verify_integrity=True).sort_index()
    parts = []
    for layer, use in ENDPOINTS.items():
        old = val[val.endpoint == layer].set_index(KEY, verify_integrity=True).sort_index()
        other = val[val.endpoint == use].set_index(KEY, verify_integrity=True).sort_index()
        pd.testing.assert_frame_equal(old[METHODS], other[METHODS])
        for (crop, year, src), block in old.groupby(level=EVENT):
            item = ITEMS[layer][crop]
            x = block[METHODS].reset_index()
            x["layer"], x["item"] = layer, item
            years = [f"Y{i}" for i in range(year-3, year+1)]
            for name, elem in METRICS.items():
                table = bal.loc[(item, elem)]
                assert set(table.Unit) == ({"kg/cap"} if elem == 645 else {"1000 t"})
                records = table.reindex(x.country)
                v = records[years].replace("", np.nan).astype(float).to_numpy()
                if elem != 645:
                    v *= 1000
                med, obs = np.median(v[:, :3], axis=1), v[:, 3]
                loss = np.maximum(0., 1-obs/np.where(med>0, med, np.nan))
                if elem != 645:
                    check = block if elem == 5301 else other.loc[block.index]
                    for field, values in (("expected", med), ("observed", obs), ("loss", loss)):
                        np.testing.assert_allclose(check[field], values, atol=1e-10,
                                                   rtol=1e-10, equal_nan=True)
                x[name+"_base"], x[name+"_observed"], x[name+"_loss"] = med, obs, loss
                x[name+"_flag"] = records[years[-1]+"F"].to_numpy()
                x[name+"_negative"] = (v<0).any(axis=1)
                x[name+"_negative_years"] = ["|".join(
                    yearcode[1:] for yearcode, val in zip(years, row) if val < 0)
                    for row in v]
            x["match"] = x[METHODS+["supply_loss","food_loss"]].notna().all(axis=1)
            x["clean"] = x.match & ~x.supply_negative & ~x.food_negative
            x["pc_match"] = x.clean & x.percap_loss.notna() & ~x.percap_negative
            parts.append(x)
    return pd.concat(parts, ignore_index=True)


def membership(x):
    # Count strictly higher ranks, distributing any cut through tied ranks equally.
    ahead = x.rank(method="min", ascending=False) - 1
    tied = x.groupby(x).transform("size")
    w = ((.2*len(x)-ahead)/tied).clip(0, 1)
    np.testing.assert_allclose(w.sum(), .2*len(x))
    return w


def score(data):
    results = []
    for (crop, year, src, layer), g in data.groupby(EVENT+["layer"]):
        for name, element in METRICS.items():
            col = name + "_loss"
            panels = {"pc_match": g[g.pc_match]}
            if name != "percap":
                panels.update(archive=g.dropna(subset=METHODS+[col]), match=g[g.match],
                              clean=g[g.clean])
                panels["archive_clean"] = panels["archive"].loc[~g[name + "_negative"]]
            for variant, x in panels.items():
                assert len(x) >= 5
                actual = x[col]
                hit = membership(actual)
                for method in METHODS:
                    pred = x[method]
                    results.append(dict(crop=crop, year=year, sources=src, layer=layer,
                        variant=variant, outcome=name, element=element, method=method, n=len(x),
                        rho=pred.rank().corr(actual.rank()), top20=membership(pred)@hit/(.2*len(x))))
    scores = pd.DataFrame(results)
    original = pd.read_csv(OLD/"event_scores.csv", dtype={"sources": str})
    original = original[(original.threshold==.15)&(original.outcome=="loss")&
                        original.method.isin(METHODS)&original.endpoint.isin(
                            [*ENDPOINTS, *ENDPOINTS.values()])]
    chk = scores[scores.variant=="archive"].copy()
    chk["endpoint"] = np.where(chk.outcome=="supply", chk.layer, chk.layer.map(ENDPOINTS))
    keys = EVENT+["method","endpoint"]
    for k in ["rho","n","top20"]:
        left = chk.set_index(keys)[k].sort_index()
        right = original.set_index(keys)[k].sort_index()
        pd.testing.assert_series_equal(left, right, check_exact=False, atol=1e-10, rtol=1e-10)
    return scores


def aggregate(scores):
    by = ["layer", "variant", "outcome", "method"]
    groups = []
    for period, g in [("early",scores[scores.year<2020]), ("late",scores[scores.year>=2020]),
                      ("all",scores)]:
        z = g.groupby(by).agg(events=("year","size"), years=("year","nunique"),
            markets=("n","sum"), n_rho=("rho","count"), rho=("rho","mean"), top20=("top20","mean"))
        groups.append(z.reset_index().assign(period=period))
    paired = []
    for (layer, variant), g in scores[(scores.year>=2020)&scores.variant.isin(
            ["match", "clean"])].groupby(["layer","variant"]):
        for metric in ("rho","top20"):
            wide = g.pivot(index=EVENT, columns=["outcome","method"], values=metric)
            contrasts = [((q,a),(q,b)) for a,b in [("adjusted","network"),
                        ("network","dependence"),("adjusted","dependence")] for q in ("food","supply")]
            contrasts.extend([(("food",m),("supply",m)) for m in METHODS])
            for lhs, rhs in contrasts:
                diff = (wide[lhs]-wide[rhs]).dropna()
                blocks = diff.groupby(level="year").agg(["sum","count"])
                n = len(blocks)
                ids = np.array(list(product(range(n), repeat=n)))
                samples = blocks["sum"].values[ids].sum(1)/blocks["count"].values[ids].sum(1)
                lo, hi = np.quantile(samples,[.025,.975])
                paired.append(dict(layer=layer, variant=variant, metric=metric,
                    left="/".join(lhs),right="/".join(rhs),events=len(diff),years=n,
                    draws=len(ids),delta=diff.mean(),low=lo,high=hi))
    return pd.concat(groups,ignore_index=True), pd.DataFrame(paired)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions.")
    evidence = inputs()
    monthly, stats = policy()
    values = annual()
    scores = score(values)
    summary, paired = aggregate(scores)
    OUT.mkdir(parents=True, exist_ok=True)
    for key, df in dict(inputs=evidence, windows=monthly, policy=stats, panel=values,
                        events=scores, summary=summary, paired=paired).items():
        save(df,key)
    print(len(monthly), "monthly rows,", len(stats), "window summaries,",
          len(scores[scores.variant=="archive"]), "old annual scores checked")
    print(summary.query("period=='late' and variant in ['match','clean','pc_match']").to_string(index=False))
    print(paired.query("variant=='match' and metric=='rho'").to_string(index=False))

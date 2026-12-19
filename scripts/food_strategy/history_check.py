"""Independent historical ranking audit. No strategy solver or model training.

Run from the project root with python scripts/food_strategy/history_check.py.
Reconstruct the event set, factual outcomes and trade-based predictors from
FAOSTAT. Only the old network projections come from the integrated simulation.
"""
from pathlib import Path
from itertools import product
from functools import lru_cache
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.io import mmread
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[2]
FAO = ROOT / "data/faostat/derived"
OLD = ROOT / "outputs/food_robustness/integrated"
OUT = ROOT / "outputs/food_strategy"
LABER = ROOT / "data/fabio_2013/input"
MODEL_INPUTS = ["trade", "nu", "alpha", "beta", "eta_prod", "eta_exp", "x0", "startstock"]
ITEMS = {"maize": 51, "soy": 106, "wheat": 121, "rice": 89}
TM = {"maize": 56, "soy": 236, "wheat": 15, "rice": 30}
FBS = {"maize": 2514, "soy": 2555, "wheat": 2511, "rice": 2807}
MEAT = {"maize": 2734, "soy": 2733}
KEY = ["crop", "year", "threshold", "sources"]
SCORES = ["dependence", "network", "adjusted"]
STAGES = ["average", "geometric", "bottleneck", "weighted"]
THRESHOLDS = (.10, .15, .20)


def divide(x, y):
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    return np.divide(x, y, out=np.zeros_like(x), where=y > 0)


def balances(path, start, unit):
    cols = {f"Y{i}": i for i in range(start, 2025)}
    lookup = {"Item Code": "item", "Element Code": "element", "Area Code": "country"}
    a = pd.read_parquet(path, columns=[*lookup, "Unit", *cols]).rename(columns=lookup | cols)
    a = a[a.Unit == unit].copy()
    for field in lookup.values():
        a[field] = a[field].astype(int)
    a = a[a.country < 1000].set_index(["item", "element", "country"], verify_integrity=True)
    return a[list(cols.values())].replace("", np.nan).astype(float).sort_index()


def trade_matrices():
    """First key is the reporting side, rows are always sellers."""
    keys = ["Reporter Country Code", "Partner Country Code", "Item Code", "Element Code"]
    dates = [f"Y{i}" for i in range(2011, 2025)]
    d = pd.read_parquet(FAO / "TM.parquet", columns=keys + ["Unit"] + dates)
    d.columns = ["r", "p", "item", "side", "unit"] + dates
    d = d.astype({k: int for k in ("r", "p", "item", "side")})
    d = d[(d.r < 1000) & (d.p < 1000) & (d.r != d.p) & d.item.isin(TM.values())]
    assert set(d.unit) == {"t"} and not d.duplicated(["item", "side", "r", "p"]).any()
    data = {}
    for (item, side), g in d.groupby(["item", "side"]):
        seller, buyer = ("p", "r") if side == 5610 else ("r", "p")
        values = g[dates].replace("", np.nan).astype(float)
        for col in dates:
            pos = values[col] > 0
            assert not (values[col] < 0).any()
            rows = g.loc[pos, [seller, buyer]].copy()
            rows["q"] = values.loc[pos, col]
            data[side, item, int(col[1:])] = rows.pivot(
                index=seller, columns=buyer, values="q").fillna(0)
    return data


def register(trade, production):
    """Reconstruct candidate sources before inspecting any buyer outcome."""
    candidates = []
    for crop, item in TM.items():
        q = production.loc[(27 if crop == "rice" else item, 5510)]
        exports = {}
        for y in range(2011, 2025):
            t = trade[5910, item, y]
            # The archive has zeros within the graph but no entry for absent nodes.
            exports[y] = t.sum(axis=1).reindex(t.index.union(t.columns), fill_value=0)
        exports = pd.DataFrame(exports)
        shares = exports.div(exports.sum(axis=0))
        for y in range(2014, 2025):
            share = shares.loc[:, y-3:y-1].mean(axis=1, skipna=False)
            normal = q.loc[:, y-5:y-1].median(axis=1, skipna=False)
            for i in share[share >= .01].index:
                old, current = normal.get(i, np.nan), q[y].get(i, np.nan)
                before = exports.loc[i, y-1]
                candidates.append(dict(crop=crop, year=y, source=i, share=share[i],
                    normal=old, production=current, drop=1-current/old if old > 0 else np.nan,
                    export_change=exports.loc[i, y]/before-1 if before > 0 else np.nan))
    a = pd.DataFrame(candidates)
    check = pd.read_csv(OLD / "candidate_events.csv")
    ids = ["crop", "year", "source"]
    pd.testing.assert_frame_equal(a.set_index(ids).sort_index(),
        check[a.columns].set_index(ids).sort_index(), check_exact=False, rtol=1e-10, atol=1e-10)
    events = []
    for th in THRESHOLDS:
        hits = a[a["drop"] >= th]
        for (crop, y), g in hits.groupby(["crop", "year"]):
            prev = hits[(hits.crop == crop) & (hits.year == y-1)]
            start = g[~g.source.isin(prev.source)]
            if not start.empty:
                events.append(dict(crop=crop, year=y, threshold=th,
                    sources=",".join(map(str, sorted(start.source))), n_sources=len(start),
                    exports_not_lower=int(start.export_change.ge(0).sum()),
                    export_missing=int(start.export_change.isna().sum())))
    events = pd.DataFrame(events).sort_values(KEY).reset_index(drop=True)
    archive = pd.read_csv(OLD / "event_register.csv", dtype={"sources": str})
    assert archive.unmapped.isna().all()
    pd.testing.assert_frame_equal(events[KEY], archive[KEY].sort_values(KEY).reset_index(drop=True))
    return a, events


def exposures(q, sources, ids, supply):
    """One simultaneous round of *potential* displacement, not an equilibrium.

    Exclude shock sources as buyers in this diagnostic. Positive direct buyers
    are protected. Unfulfilled requests are not reassigned to another seller.
    """
    direct = q.loc[q.index.isin(sources)].sum(axis=0)
    other = q.loc[~q.index.isin(sources), ~q.columns.isin(sources)]
    need = .20 * direct.reindex(other.columns).to_numpy()
    alt = other.to_numpy()
    requested = alt * np.minimum(.10, divide(need, alt.sum(axis=0)))
    free = alt[:, need == 0].sum(axis=1)
    diversion = np.minimum(.10, divide(requested.sum(axis=1), free))
    lost = pd.Series(diversion @ alt, index=other.columns).where(need == 0, 0.)
    np.testing.assert_allclose(lost.sum(), np.minimum(.10*free, requested.sum(axis=1)).sum())
    assert (requested.sum(axis=0) <= need + 1e-6).all()
    frame = pd.DataFrame(index=pd.Index(ids, name="country"))
    frame["volume"] = direct.reindex(ids, fill_value=0)
    frame["imports"] = q.sum(axis=0).reindex(ids, fill_value=0)
    frame["lag_supply"] = supply
    frame["no_trade_record"] = ~frame.index.isin(q.index.union(q.columns))
    frame["dependence"] = frame.volume / frame.lag_supply
    frame["import_ratio"] = frame.imports / frame.lag_supply
    frame["pressure"] = lost.reindex(ids, fill_value=0) / frame.lag_supply
    frame["third"] = (frame.imports > 0) & (frame.volume == 0)
    return frame


def panel(trade, events, balance):
    model = pd.read_parquet(OLD / "validation.parquet")
    countries = set(pd.read_csv(FAO / "regions.csv").fao_code.astype(int)) - {999}
    frames = []
    for e in events.itertuples(index=False):
        crop, y = e.crop, e.year
        src = set(map(int, e.sources.split(",")))
        raw = balance.loc[(FBS[crop], 5301)]
        ids = sorted((countries - src).intersection(raw.index[raw[y-1] > 0]))
        q = trade[5610, TM[crop], y-1]
        x = exposures(q, src, ids, raw[y-1])
        endpoints = {"raw": raw}
        if crop in MEAT:
            endpoints["production"] = balance.loc[(MEAT[crop], 5511)]
            endpoints["terminal"] = balance.loc[(MEAT[crop], 5301)]
        for ep, b in endpoints.items():
            r = x.copy()
            d = b.reindex(ids)
            r["expected"] = d.loc[:, y-3:y-1].median(axis=1, skipna=False)
            r["observed"] = d[y]
            r["signed"] = 1 - r.observed / r.expected.where(r.expected > 0)
            r["loss"] = r.signed.clip(lower=0)
            r["crop"], r["year"], r["threshold"], r["sources"] = crop, y, e.threshold, e.sources
            r["endpoint"] = ep
            frames.append(r.reset_index())
    index = KEY + ["country", "endpoint"]
    reconstructed = pd.concat(frames, ignore_index=True).set_index(index, verify_integrity=True).sort_index()
    old = model[model.endpoint.isin(["raw", "production", "terminal"])]
    old = old.set_index(index, verify_integrity=True).sort_index()
    pd.testing.assert_index_equal(reconstructed.index, old.index)
    for col in ("volume", "dependence", "no_trade_record", "expected", "observed", "loss", "signed"):
        np.testing.assert_allclose(reconstructed[col], old[col], rtol=1e-10, atol=1e-10, equal_nan=True)
    # Network risk forecasts are intentionally reused, never estimated from outcomes.
    return reconstructed.join(old[["network", "adjusted"] + STAGES]).reset_index()


def check_fixed_network(data, trade):
    """Rebuild raw-commodity baseline and shock in levels, independent of old code.

    Only the legacy historical stress uses repeated harvest losses and endogenous
    same-crop input feedback here. It is not the new within-season specification.
    """
    arrays = {k: mmread(LABER / f"sparse_{k}.mtx").tocsr() for k in MODEL_INPUTS}
    regions = pd.read_csv(FAO / "regions.csv").sort_values("lab_id0")
    np.testing.assert_array_equal(regions.lab_id0, np.arange(len(regions)))
    ids = regions.fao_code.to_numpy()
    output = arrays["alpha"] @ arrays["nu"]
    checks = []
    for crop, subset in data[data.endpoint == "raw"].groupby("crop"):
        j = np.arange(ITEMS[crop], 24000, 125)
        local = output[j].copy()
        local.eliminate_zeros()
        assert np.isin(local.indices, j).all()
        prod = arrays["eta_prod"][j].toarray().ravel()
        share = arrays["eta_exp"][j].toarray().ravel()
        x0 = arrays["x0"][j].toarray().ravel()
        stock = arrays["startstock"][j].toarray().ravel()
        scales = local[:, j].toarray() * prod
        external = np.asarray(arrays["beta"][j].sum(axis=1)).ravel()
        planned = arrays["trade"][j][:, j].toarray() * (x0 * share)
        for (_, year, th, src), sample in subset.groupby(KEY):
            t = trade[5610, TM[crop], year-1]
            q = t.reindex(index=ids, columns=ids, fill_value=0).to_numpy().T
            allocation = divide(q, q.sum(axis=0))
            routed = allocation * planned.sum(axis=0)
            missing = (planned.sum(axis=0) > 0) & (q.sum(axis=0) == 0)
            assert missing.any()  # A positive 2013 supply margin has no route.
            shock = np.isin(ids, list(map(int, src.split(","))))
            base, hit = x0.copy(), x0.copy()
            for step in range(10):
                opening = stock if step == 0 else 0
                base = scales @ base + external + opening + allocation @ (share * base)
                harvest = scales @ hit + external
                hit = (harvest - .2 * shock * np.maximum(harvest, 0) +
                       opening + allocation @ (share * hit))
            normal = base * (1 - share)
            shortage = (base - hit) * (1 - share)
            raw = np.where(normal < 1e-8, np.nan,
                           divide(np.where(shortage > 1e-8, shortage, 0), normal))
            forecast = pd.Series(raw, index=ids).reindex(sample.country).to_numpy()
            old = sample.network.to_numpy()
            np.testing.assert_allclose(forecast, old, rtol=0, atol=1e-9, equal_nan=True)
            checks.append(dict(crop=crop, year=year, threshold=th, sources=src,
                n_scores=np.isfinite(old).sum(), max_error=np.nanmax(np.abs(old - forecast)),
                mapped_tonnes_share=q.sum()/t.to_numpy().sum(), missing_exporters=missing.sum(),
                import_margin_l1=np.abs(routed.sum(axis=1)-planned.sum(axis=1)).sum()/planned.sum()))
    return pd.DataFrame(checks)


def ranked(values):
    """Midrank and fractional membership of the highest fifth, including ties."""
    x = np.asarray(values, float)
    rank = rankdata(x)
    above = rankdata(-x, method="min") - 1
    tied = rankdata(-x, method="max") - above
    top = np.clip((.2*len(x) - above) / tied, 0, 1)
    np.testing.assert_allclose(top.sum(), .2 * len(x))
    return rank, top


def evaluate(panel):
    scores, counts, rankings = [], [], []
    for key, group in panel.groupby(KEY + ["endpoint"]):
        meta = dict(zip(KEY + ["endpoint"], key))
        ep, th = meta["endpoint"], meta["threshold"]
        if th != .15 and ep != "raw":
            continue
        sample = group.dropna(subset=["loss"] + SCORES)
        core = sample.dropna(subset=STAGES) if ep == "production" else sample
        counts.append(dict(**meta, eligible=len(group), observed=group.loss.notna().sum(),
                           matched=len(sample), common=len(core), positive_imports=(core.imports > 0).sum(),
                           third=int(core.third.sum()), pressure_positive=int((core.pressure > 0).sum())))
        variants = [("main", core, SCORES + (STAGES if ep == "production" else []), "loss")]
        if ep == "production":
            variants.append(("all_producers", sample, SCORES, "loss"))
        if ep == "raw" and th == .15:
            variants.extend([("signed", core, SCORES, "signed"),
                             ("positive_imports", core[core.imports > 0], SCORES, "loss"),
                             ("direct_only", core[core.volume > 0], SCORES, "loss"),
                             ("third", core[core.third], ["import_ratio", "pressure", "network", "adjusted"], "loss")])
            # Post-hoc sensitivity only. One late event has just six eligible importers.
            if core.third.sum() >= 20:
                variants.append(("third_n20", core[core.third],
                                 ["import_ratio", "pressure", "network", "adjusted"], "loss"))
        for variant, a, methods, outcome in variants:
            if len(a) < 5:
                continue
            y, top_y = ranked(a[outcome])
            if variant in ("main", "third") and th == .15:
                table = a[KEY + ["endpoint", "country", "loss"]].copy()
                table["variant"] = variant
                table["actual_rank"], table["actual_top20"] = len(a)+1-y, top_y
            for method in methods:
                rank, top = ranked(a[method])
                if variant in ("main", "third") and th == .15:
                    table[method+"_rank"], table[method+"_top20"] = len(a)+1-rank, top
                valid = np.ptp(rank) > 0 and np.ptp(y) > 0
                rho = np.corrcoef(rank, y)[0, 1] if valid else np.nan
                scores.append(dict(**meta, variant=variant, method=method, n=len(a),
                    rho=rho, top20=top @ top_y / (.2*len(a)), constant=bool(np.ptp(rank) == 0)))
            if variant in ("main", "third") and th == .15:
                rankings.append(table)
    result = pd.DataFrame(scores)
    # Score only after rebuilding the complete panel, then compare with the old table.
    archive = pd.read_csv(OLD / "event_scores.csv", dtype={"sources": str})
    key = KEY + ["endpoint", "method"]
    check = result[result.variant == "main"].merge(archive[archive.outcome == "loss"],
            how="left", on=key, validate="1:1", suffixes=("", "_old"))
    assert check.n_old.notna().all()
    for metric in ("rho", "top20", "n"):
        np.testing.assert_allclose(check[metric], check[metric+"_old"], atol=1e-10, equal_nan=True)
    return result, pd.DataFrame(counts), pd.concat(rankings, ignore_index=True)


@lru_cache(None)
def resamples(years):
    """Every ordered resample of the late (at most five) year blocks."""
    assert 1 < years <= 5
    return np.array(list(product(range(years), repeat=years)), dtype=int)


def paired(scores):
    intervals, leaveout = [], []
    for (ep, th, variant), g in scores[scores.year >= 2020].groupby(["endpoint", "threshold", "variant"]):
        base = "import_ratio" if variant.startswith("third") else "dependence"
        pairs = [(k, base) for k in g.method.unique() if k != base]
        pairs.append(("adjusted", "network"))
        if variant.startswith("third"):
            pairs.append(("pressure", "network"))
        if ep == "production" and variant == "main":
            pairs.extend((k, "network") for k in STAGES)
        for metric in ("rho", "top20"):
            wide = g.pivot(index=["year", "crop", "sources"], columns="method", values=metric)
            for method, ref in pairs:
                d = (wide[method] - wide[ref]).dropna().rename("diff").reset_index()
                if d.year.nunique() < 2:
                    continue
                by_year = d.groupby("year")["diff"].agg(["sum", "count"]).to_numpy()
                draws = by_year[resamples(len(by_year))].sum(axis=1)
                lo, hi = np.quantile(draws[:, 0] / draws[:, 1], [.025, .975])
                # Descriptive sign test, conditional on year-level sign symmetry.
                signs = np.array(list(product([-1, 1], repeat=len(by_year))))
                flipped = signs @ by_year[:, 0]
                sign_p = np.mean(np.abs(flipped) >= abs(by_year[:, 0].sum()) - 1e-12)
                meta = dict(endpoint=ep, threshold=th, variant=variant,
                            method=method, reference=ref, metric=metric)
                intervals.append(dict(**meta, n_events=len(d), n_years=len(by_year), draws=len(draws),
                    delta=d["diff"].mean(), low=lo, high=hi, sign_p=sign_p,
                    wins=(d["diff"] > 1e-12).sum(),
                    ties=(d["diff"].abs() <= 1e-12).sum()))
                src = d.sources.str.split(",")
                for category, labels in [("year", d.year.unique()), ("crop", d.crop.unique()),
                                         ("source", sorted(set(src.explode())))]:
                    for label in labels:
                        omit = src.map(lambda v: label in v) if category == "source" else d[category].eq(label)
                        valid = d.loc[~omit, "diff"]
                        if len(valid):
                            leaveout.append(dict(**meta, category=category, omitted=label,
                                n_events=len(valid), delta=valid.mean()))
    return pd.DataFrame(intervals), pd.DataFrame(leaveout)


def summarize(scores):
    groups = []
    for name, rows in [("early", scores[scores.year < 2020]),
                       ("late", scores[scores.year >= 2020]), ("all", scores)]:
        stats = rows.groupby(["endpoint", "threshold", "variant", "method"]).agg(
            events=("n", "size"), years=("year", "nunique"), markets=("n", "sum"),
            n_rho=("rho", "count"), rho=("rho", "mean"), top20=("top20", "mean"))
        groups.append(stats.reset_index().assign(period=name))
    return pd.concat(groups, ignore_index=True)


def main():
    if not __debug__:
        raise RuntimeError("The audit requires Python assertions. Disable -O.")
    trade = trade_matrices()
    candidates, events = register(trade, balances(FAO/"QCL.parquet", 2009, "t"))
    data = panel(trade, events, balances(OLD/"FBS.parquet", 2010, "1000 t") * 1000)
    margins = check_fixed_network(data, trade)
    scores, coverage, rankings = evaluate(data)
    summary = summarize(scores)
    intervals, leaveout = paired(scores)
    assert np.allclose(ranked([1, 1, 1, 1, 1])[1], .2)
    assert np.allclose(ranked([4, 3, 4, 2, 1])[1], [.5, 0, .5, 0, 0])
    assert np.allclose(ranked([6, 5, 4, 3, 2, 1])[1], [1, .2, 0, 0, 0, 0])
    assert scores.top20.between(0, 1 + 1e-12).all()
    assert data.loc[data.third, "dependence"].eq(0).all()
    inputs = [FAO/"TM.parquet", FAO/"QCL.parquet", FAO/"regions.csv", OLD/"FBS.parquet",
              OLD/"validation.parquet", OLD/"candidate_events.csv", OLD/"event_register.csv",
              OLD/"event_scores.csv"] + [LABER/f"sparse_{k}.mtx" for k in MODEL_INPUTS]
    audit = dict(
        input_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in inputs},
        source_years=int((candidates["drop"] >= .15).sum()),
        no_export_decline=int(((candidates["drop"] >= .15) & (candidates.export_change >= 0)).sum()),
        events=int((events.threshold == .15).sum()),
        recreated_event_rows=len(events), recreated_market_rows=len(data),
        fixed_raw_scores=int(margins.n_scores.sum()), max_fixed_raw_error=margins.max_error.max(),
        reproduced_event_scores=int((scores.variant == "main").sum()),
        checks=["candidate and event registration", "market index", "direct dependence",
                "observed, expected, positive and signed supply loss", "tie weights",
                "legacy sample size, Spearman and top quintile", "proxy displacement balance",
                "legacy raw fixed network vs independent propagation in levels"],
        reused=["network (raw cross-checked)", "adjusted"] + STAGES)
    tables = dict(candidates=candidates, events=events, coverage=coverage, scores=scores,
                  summary=summary, paired=intervals, leaveout=leaveout, rankings=rankings, margins=margins)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(OUT/f"history_{name}.csv", index=False, encoding="utf-8-sig")
    data.to_parquet(OUT/"history_panel.parquet", index=False)
    pd.testing.assert_frame_equal(data, pd.read_parquet(OUT/"history_panel.parquet"))
    (OUT/"history_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("Historical panel, events and ranking checks passed.")
    print(summary.query("threshold == .15 and period == 'late' and variant in ['main','third']").to_string(index=False))


if __name__ == "__main__":
    main()

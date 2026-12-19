"""Read-only numerical acceptance checks for this 2013 network / 2024 archive.

No solver or mutable output imports. Constants below are regression anchors
for this particular sample and menu design, not population estimates.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "outputs/food_strategy"
CROPS = ("maize", "soy")
GOALS = ("raw", "prod", "terminal")
MODES = ("NE", "joint", "global", "no", "share", "limited")
KEY = ["case", "objective", "regime"]
EPS = 1e-10


def require(condition, message):
    if not bool(condition):
        raise AssertionError(message)


def close(x, y, label, atol=1e-12):
    np.testing.assert_allclose(np.asarray(x, dtype=float), np.asarray(y, dtype=float),
                               atol=atol, rtol=1e-10, equal_nan=False, err_msg=label)


def csv(name):
    return pd.read_csv(OUT / (name + ".csv"), float_precision="round_trip")


def records(pattern, columns=None):
    tables = []
    for crop in CROPS:
        name = pattern.format(crop)
        tables.append(pd.read_parquet(OUT / name, columns=columns) if name.endswith(".parquet")
                      else csv(name))
    return pd.concat(tables, ignore_index=True)


def aligned(frame, keys, ref_index):
    x = frame.set_index(keys, verify_integrity=True)
    require(len(x) == len(ref_index) and ref_index.isin(x.index).all(), f"key mismatch: {keys}")
    return x.reindex(ref_index)


def legacy():
    audit = json.loads((OUT / "audit_checks.json").read_text(encoding="utf8"))
    require(len(audit["matched_legacy_manifest"]) == 13 and len(audit["matched_paper_catalog"]) == 4,
            "legacy evidence inventory")
    for r in audit["checks"].values():
        require(max(r["round_max_abs_errors"].values()) < 2e-6, "legacy reconstruction error")
    ids = ["scenario_id", "round"]
    d = csv("audit_locations")
    require(len(d) == 5760 and not d.duplicated(ids + ["area_id"]).any(), "legacy market panel")
    close(d.net_t, d.available_t - d.baseline_t, "legacy net", 1e-6)
    close(d.gap_t, (-d.net_t).clip(lower=0), "legacy positive shortages", 1e-6)
    r = csv("audit_rounds").set_index(ids, verify_integrity=True).sort_index()
    require(len(r) == 30 and set(r.index.get_level_values(0)) == {6030, 6031, 6037}, "legacy runs")
    close(r.world_gap_t, d.groupby(ids).gap_t.sum(), "legacy world", 1e-6)
    close(r.world_gap_t, r.buyer_t+r.others_t, "legacy geography", 1e-6)
    close(r.world_net_t, r.production_delta_t+r.imports_delta_t+r.release_home_t-r.reserved_delta_t,
          "legacy production, imports, release, reservation", 1e-6)
    close(r.stock_close_t, r.stock_open_t+r.parked_t-r.release_t, "legacy stock", 1e-6)
    close(r.stock_open_t, r.groupby(level=0).stock_close_t.shift(fill_value=0), "legacy stock carry", 1e-6)
    close(r.buy_t, r.lost_t, "legacy redirection", 1e-6)
    s = csv("audit_summary").set_index(["window", "scenario_id"], verify_integrity=True)
    for w, v in [("mean_1_10", r.groupby(level=0).mean(numeric_only=True)),
                 ("round_1", r.xs(1, level=1)), ("round_10", r.xs(10, level=1))]:
        v = v.select_dtypes("number")
        close(s.loc[w].loc[v.index, v.columns], v, "legacy summary " + w, 1e-6)
    for v in csv("audit_comparisons").itertuples():
        a, b = s.loc[(v.window, v.treatment)], s.loc[(v.window, v.control)]
        close([v.buyer_relief_t, v.others_change_t, v.world_gap_change_t],
              [b.buyer_t-a.buyer_t, a.others_t-b.others_t, v.others_change_t-v.buyer_relief_t],
              "legacy contrast", 1e-6)
    close(s.loc[("mean_1_10", 6037)].buyer_t-s.loc[("mean_1_10", 6030)].buyer_t,
          2134092.535246496, "legacy reference", 1e-6)


def analytic():
    checks = csv("theory_checks")
    require(len(checks) == 18 and checks.analytic_match.all(), "analytic vs enumerated solutions")
    for den, n, ne in [(10, 1680, [7, 7, 24]), (20, 18525, [18, 18, 77])]:
        t = checks[checks.grid_denominator == den]
        require(len(t) == 9 and t.profiles.eq(n).all(), "theory menu")
        x = t.pivot(index="goal", columns="regime", values="optimal_orders")
        close(x.loc[["raw", "production", "terminal"], "NE"], ne, "analytic pure equilibria")
    d = csv("theory_orders")
    for buyer in "AB":
        require((d["x"+buyer]+d["y"+buyer] <= 1+1e-12).all(), "excess demand")
        close(d.loc[d.regime == "NE", "continuous_regret_"+buyer], 0, "continuous deviation")
    close(d.qA+d.qB, np.minimum(d.xA+d.xB, 1), "shared capacity")
    close(d.new_stock, 2-d.resale_C-d.resale_D-d.resale_E, "analytic inventory")
    close(d.raw_WORLD, d.new_stock, "analytic raw balance")
    close(d.production_WORLD, d.terminal_WORLD, "analytic terminal trade balance")
    for goal in ("raw", "production", "terminal"):
        close(d[goal+"_WORLD"], d[goal+"_AB"]+d[goal+"_CDE"], "analytic groups")
    for v in csv("theory_ranges").itertuples():
        t = d[(d.goal == v.goal) & (d.regime == v.regime)]
        col = v.outcome+"_"+v.group
        close([v.min_t, v.max_t, v.min_avg_rate, v.max_avg_rate],
              [t[col].min(), t[col].max(), t["mean_"+col].min(), t["mean_"+col].max()],
              "analytic ranges", 1e-10)
    ledger = csv("theory_ledger").groupby(["policy", "round"]).sum(numeric_only=True)
    close(ledger.raw_gap_t.groupby(level=0).cumsum(), ledger.source_stock_close_t, "analytic stock carry")
    close(ledger.final_stage_gap_t-ledger.reserved_export_gap_t+ledger.inbound_gap_t,
          ledger.terminal_gap_t, "analytic terminal delivery")
    close(ledger.inbound_gap_t, ledger.groupby(level=0).reserved_export_gap_t.shift(fill_value=0),
          "analytic delivery delay")


def main_panel():
    df = records("games_{}.parquet")
    p = records("pairs_{}")
    sample = p[p["sample"]].set_index("case", verify_integrity=True)
    require(len(p) == 9647 and sample.groupby("crop").size().to_dict() == {"maize": 550, "soy": 192},
            "sample changed")
    require(p.loc[p.category == "tight", "sample"].all() and
            sample.category.value_counts().to_dict() == {"tight": 371, "slack": 371}, "sample strata")
    idx = pd.MultiIndex.from_product([sample.index, GOALS, MODES], names=KEY)
    df = aligned(df, KEY, idx).reset_index()
    close(df.shock_t, sample.initial.reindex(df.case), "sample shock", 1e-6)
    require(df.category.eq(sample.category.reindex(df.case).to_numpy()).all(), "sample categories")
    valid = df[df.solutions > 0]
    require((valid.solutions <= valid.profiles).all(), "more solutions than profiles")
    for goal in GOALS:
        x = valid[valid.objective == goal]
        close(x.g, x["global_"+goal], "world objective")
        close(x.local, x["local_"+goal], "local objective")
    for k in ("raw", "terminal"):
        close(valid[k+"_t"], valid[k+"_local_t"]+valid[k+"_other_t"], "market components", 1e-6)
    close(valid.first_impact, valid.stock1, "zero initial blocked stock", 1e-6)
    close(valid.stock1*10+valid.resold, valid.shock_t, "first batch inventory", 1e-6)
    close(valid.stock_end, valid.raw_t, "ten-batch inventory", 1e-6)
    require((valid.stock_end >= valid.stock1-1e-6).all(), "stock fell without uncovered claims")
    require(valid.loc[valid.regime == "limited", ["poolgap", "premium"]].isna().all().all(),
            "limited-information requests need not belong to the common menu")
    common = valid[valid.regime != "limited"]
    require((common[["poolgap", "premium"]] >= -1e-13).all().all(), "negative planner gap")
    close(common[common.regime == "global"].premium, 0, "global minimum")
    close(common[common.regime == "joint"].poolgap, 0, "joint minimum")
    ne = df[df.regime == "NE"].copy()
    pure = ne[ne.solutions > 0]
    require(len(pure) == 2203 and (pure.regret <= EPS).all(), "main pure responses")
    require(ne.eligible_PE.eq(ne.solutions > 0).all() and ne.eligible_PE.eq(ne.min_regret <= EPS).all(),
            "pure availability vs minimum deviation")
    require(ne[ne.solutions == 0].g.isna().all(), "missing pure outcome imputed")
    for name in ("g", "local"):
        require(((pure[name] >= pure[name+"_min"]) & (pure[name] <= pure[name+"_max"])).all(),
                "representative outside solution range")
    for ref in ("no", "share"):
        y = pure.merge(df[df.regime == ref], on=KEY[:2], validate="1:1", suffixes=("", "_ref"))
        all_conflict = (y.local_max < y.local_ref-EPS) & (y.g_min > y.g_ref+EPS)
        rep = (y.local < y.local_ref-EPS) & (y.g > y.g_ref+EPS)
        require(y[ref+"_all"].eq(all_conflict).all() and y[ref+"_rep"].eq(rep).all(),
                f"{ref} universal / representative conflict")
        possible = (y.local_min < y.local_ref-EPS) & (y.g_max > y.g_ref+EPS)
        any_conflict = y[ref+"_any"].eq(True)
        require((~all_conflict | rep).all() and (~rep | any_conflict).all()
                and (~any_conflict | possible).all(), "conflict quantifiers")
        close(y[ref+"_lgain"], y.local_ref-y.local, "local improvement")
        close(y[ref+"_gharm"], y.g-y.g_ref, "world harm")
    for r in csv("conflict").itertuples():
        d = ne[(ne.category == r.category) & (ne.objective == r.objective)]
        e = d[d.solutions > 0]
        close([r.total, r.pure, r.multiple, r.no_all, r.no_any, r.share_all, r.share_any, r.both,
               r.joint_strict, r.global_strict, r.avg_g, r.avg_l, r.avg_ineff],
              [len(d), len(e), (e.solutions > 1).sum(), e.no_all.sum(), e.no_any.sum(),
               e.share_all.sum(), e.share_any.sum(), (e.no_all & e.share_all).sum(),
               (e.poolgap > EPS).sum(), (e.premium > EPS).sum(), e.g.mean(), e.local.mean(), e.premium.mean()],
              "main conflict aggregation")
    return df


def impact(df):
    """Independent tonne conversion using the no-order reference, not a new network run."""
    measures = csv("min_impact")
    require(not measures.duplicated(["case", "variant"]).any(), "duplicate impact rows")
    anchors = {"main": [51, 1, 0, 0], "fine": [51, 1, 0, 0],
               "free": [18, 1, 0, 0], "separate": [72, 11, 0, 0]}
    require(set(measures.variant) == set(anchors), "missing impact variants")
    for variant, expected in anchors.items():
        d = df if variant == "main" else records("{}_"+variant+".parquet")
        d = d[d.objective == "terminal"]
        n = d[(d.regime == "NE") & (d.solutions > 0)].set_index("case", verify_integrity=True)
        z = aligned(measures[measures.variant == variant], "case", n.index)
        close(z.solutions, n.solutions, "impact counts")
        no = d[d.regime == "no"].set_index("case").loc[n.index]
        local_den = no.terminal_local_t/no.local
        world_den = no.terminal_t/no.g
        require((local_den > 0).all() and (world_den > 0).all(), "terminal denominators")
        for ref in ("no", "share"):
            b = d[d.regime == ref].set_index("case").loc[n.index]
            gain = (b.local-n.local_max)*local_den
            harm = (n.g_min-b.g)*world_den
            flag = (b.local-EPS > n.local_max) & (n.g_min > b.g+EPS)
            close(z[ref+"_gain_min"], gain, "worst local relief", 1e-7)
            close(z[ref+"_harm_min"], harm, "smallest global harm", 1e-7)
            close(z[ref+"_threshold"], np.where(flag, np.minimum(gain, harm), 0), "strict threshold", 1e-7)
            if variant == "main":
                for row in csv("magnitude").query("ref == @ref").itertuples():
                    hit = n[ref+"_rep"].eq(True) & (n.terminal_t-b.terminal_t > row.threshold)
                    hit &= b.terminal_local_t-n.terminal_local_t > row.threshold
                    close([row.n, row.count], [len(n), hit.sum()], "representative threshold")
        lower = np.minimum(z.no_threshold, z.share_threshold)
        close([(lower > cut).sum() for cut in (0, 1, 10, 100)], expected, variant+" both references")


def paths(df):
    d = df.set_index(KEY)
    x = aligned(records("paths_{}"), KEY, d.index)
    pure = d.solutions > 0
    for lhs, rhs in (("g", "g"), ("local", "local"), ("global_terminal_t", "terminal_t"),
                     ("local_terminal_t", "terminal_local_t"), ("global_raw_t", "raw_t")):
        close(x.loc[pure, lhs], d.loc[pure, rhs], "path vs aggregate: "+lhs, 1e-6 if lhs.endswith("_t") else 1e-11)
    require((x.world_peak >= x.g-1e-12).all() and (x.local_peak >= x.local-1e-12).all()
            and (x.world_peak >= x.world_last-1e-12).all(), "path extrema")
    z = aligned(records("mixed_{}"), KEY, d.index[~pure])
    require(len(z) == 23 and z.status.eq("mixed").all() and z.regret.le(1e-12).all(), "mixed solutions")
    for row in z.itertuples():
        a, b = (np.array(json.loads(s), dtype=float) for s in (row.A_mix, row.B_mix))
        require(2 <= np.count_nonzero(a) == np.count_nonzero(b) <= 4, "mixed support size")
        require(a.min() >= 0 and b.min() >= 0 and a.size*b.size == d.loc[row.Index, "profiles"],
                "mixed menu and nonnegativity")
        close([a.sum(), b.sum()], [1, 1], "mixed probability")
    close(z[["g", "local"]], x.loc[z.index, ["g", "local"]], "mixed expected losses")
    q = x.xs("NE", level="regime")
    no = x.xs("no", level="regime")
    diag = aligned(records("diagnostic_{}"), KEY[:2], q.index)
    close(diag.net_harm, diag.displaced-diag.rescued-diag.recovered, "decomposition")
    close(diag.net_harm, q.g-no.g, "decomposition vs path")
    close(diag.local_gain, no.local-q.local, "member improvement")
    require(not (diag.safe & diag.feasible_global_harm).any(), "violated sufficient certificate")
    require(diag.conflict.eq((diag.net_harm > EPS) & (diag.local_gain > EPS)).all(), "diagnostic pairs")
    direct = records("direct_{}")
    require(len(direct) >= 12 and direct.direct_err.le(1e-6).all(), "direct reconstruction")
    checks = json.loads((OUT/"kernel_checks.json").read_text(encoding="utf8"))
    require({a["crop"] for a in checks} == set(CROPS) and max(a["max_full_error"] for a in checks) <= 1e-5,
            "full network vs response kernels")
    for entry in csv("time_contrasts").itertuples():
        b = x.xs(entry.comparison, level="regime")
        a = q.xs(entry.objective, level="objective")
        b = b.xs(entry.objective, level="objective").reindex(a.index)
        w = {"local": "g", "local_peak": "world_peak", "local_last": "world_last"}[entry.metric]
        close([entry.n, entry.conflict],
              [len(a), ((a[entry.metric] < b[entry.metric]-EPS) & (a[w] > b[w]+EPS)).sum()],
              "time contrast")
    future = aligned(records("next_{}"), KEY, d.index)
    close(future.harvest_at_0, 0, "fixed harvest")
    close(future.harvest_at_025*4, future.harvest_at_1, "season response", 1e-7)
    close(future.members_at_1+future.others_at_1, future.harvest_at_1, "next season geography", 1e-7)
    roll_idx = d.index[d.index.get_level_values("regime").isin(["NE", "joint", "global"])]
    rolling = aligned(records("rolling_{}"), KEY, roll_idx)
    require(rolling.solved.eq(10).all() and rolling.mixed.between(0, 10).all(), "rolling completeness")
    dif = rolling[["local", "g"]]-x.loc[roll_idx, ["local", "g"]]
    for r in csv("rolling_compare").itertuples():
        h = dif.xs((r.objective, r.regime), level=["objective", "regime"])
        close([r.n, r.lower, r.higher, r.mean_g_diff, r.member_diff],
              [len(h), (h.g < -EPS).sum(), (h.g > EPS).sum(), h.g.mean(), h.local.mean()],
              "rolling outcomes")
    return x


def inventory(x):
    for c in CROPS:
        a = pd.read_parquet(OUT/f"ledger_{c}.parquet")
        keys = ["case", "regime", "t"]
        require(not a.duplicated(keys+["iso"]).any() and a.groupby(keys).size().eq(192).all(),
                "ledger locations")
        d = a[~a.buyer]
        close(d.raw_gap, d.displaced-d.resale, "displaced customers", 1e-7)
        require((a[["stock", "raw_gap", "displaced", "resale"]] >= -1e-7).all().all(), "negative physical stock")
        t = a.groupby(keys).sum(numeric_only=True)
        close(t.blocked, t.raw_gap+t.resale, "batch balance", 1e-6)
        close(t.stock, t.raw_gap.groupby(level=[0, 1]).cumsum(), "stock by batch", 1e-6)
        end = t.xs(10, level="t")
        direct = aligned(csv("direct_"+c), keys[:2], end.index)
        close(direct.end_t, end.stock, "ledger vs direct", 1e-6)
        terminal = x.xs("terminal", level="objective").loc[end.index]
        close(terminal.global_terminal_t, t.terminal_gap.groupby(level=[0, 1]).sum(), "terminal ledger", 1e-6)
        close(terminal.global_raw_t, end.stock, "path vs ledger", 1e-6)
        orders = csv("orders_"+c)
        require((orders.received <= orders.requested+1e-7).all(), "delivery above request")
        sellers = orders.groupby(keys+["seller"]).agg(received=("received", "sum"), capacity=("capacity", "first"))
        require((sellers.received <= sellers.capacity+1e-7).all(), "joint budget exceeded")
        short = t[t.index.get_level_values("t") <= 2]
        receipts = orders.groupby(keys).received.sum().reindex(short.index, fill_value=0)
        close(short.displaced, receipts, "cross-border redirection", 1e-6)


def multi():
    x = records("multi_{}.parquet")
    roster = records("multi_sample_{}")
    ids = set(roster.loc[roster.included, "case"])
    require(len(ids) == 48 and len(x) == 48*4*18 and set(x.case) == ids, "multilateral sample")
    require(x.n_hit.eq(4).all() and not x.duplicated(KEY+["a", "variant"]).any(),
            "multilateral participant counts")
    require(x.players.str.count(r"\|").add(1).eq(x.a).all(), "autonomous count")
    require((x.groupby("case").shock_t.agg(lambda s: s.max()-s.min()) < 1e-6).all(),
            "shock changed with participation")
    ne = x[x.regime == "NE"]
    require((ne.loc[ne.solutions > 0, "regret"] <= EPS).all(), "multilateral unilateral deviation")
    for v in csv("multi_compare").itertuples():
        goal = ne[ne.objective == v.goal]
        a = goal[(goal.a == v.a) & (goal.variant == v.order)].set_index("case")
        b = aligned(goal[goal.a == 2], "case", a.index)
        pure = (a.solutions > 0) & (b.solutions > 0)
        dg = (a.g-b.g)[pure]
        dl = (a["original_"+v.goal]-b["original_"+v.goal])[pure]
        close([v.N, v.pairs, v.higher, v.lower, v.original_conflict, v.mean_dg, v.mean_original],
              [len(a), len(dg), (dg > EPS).sum(), (dg < -EPS).sum(), ((dg > EPS) & (dl < -EPS)).sum(),
               dg.mean(), dl.mean()], "matched multilateral comparison")


def history():
    report = json.loads((OUT/"history_audit.json").read_text(encoding="utf8"))
    require(report["fixed_raw_scores"] == 11516 and report["max_fixed_raw_error"] <= 1e-9 and
            report["reproduced_event_scores"] == 381, "historical reconstruction")
    sources = csv("history_candidates")
    events = csv("history_events")
    close([len(sources), (sources["drop"] >= .15).sum(), (events.threshold == .15).sum()],
          [509, 58, 28], "historical sample")
    panel = pd.read_parquet(OUT/"history_panel.parquet")
    require(len(panel) == 24393, "historical panel")
    late = panel[(panel.threshold == .15) & (panel.year >= 2020) & (panel.endpoint == "raw")]
    late = late.dropna(subset=["observed", "expected", "network", "adjusted"])
    late = late[late.expected > 0]
    close([len(late), late.third.sum()], [2042, 858], "matched historical markets")
    close(late.loss, (1-late.observed/late.expected).clip(lower=0), "historical supply loss")
    close(late.dependence, late.volume/late.lag_supply, "direct benchmark")
    scores = csv("history_scores")
    s = scores[(scores.year >= 2020) & (scores.threshold == .15) & (scores.endpoint == "raw")]
    summaries = csv("history_summary")
    summaries = summaries[(summaries.period == "late") & (summaries.threshold == .15) &
                          (summaries.endpoint == "raw")].set_index(["variant", "method"])
    ranks = csv("history_rankings")
    ranks = ranks[(ranks.year >= 2020) & (ranks.endpoint == "raw")]
    for variant, group in [("main", late), ("third", late[late.third])]:
        for (crop, year), frame in group.groupby(["crop", "year"]):
            r = ranks[(ranks.year == year) & (ranks.crop == crop) & (ranks.variant == variant)]
            r = aligned(r, "country", pd.Index(frame.country))
            close(r.loss, frame.loss, "rank panel keys")
            def ranked(z):
                # Allocate fractionally across the tied block at the quintile boundary.
                lo = z.rank(ascending=False, method="min")-1
                width = z.rank(ascending=False, method="max")-lo
                return z.rank(ascending=False), ((.2*len(z)-lo)/width).clip(0, 1)
            actual, high = ranked(frame.loss)
            close(r.actual_top20, high, "observed top quintile")
            rows = s[(s.year == year) & (s.crop == crop) & (s.variant == variant)]
            require(len(rows) == (3 if variant == "main" else 4), "historical method coverage")
            for entry in rows.itertuples():
                pred, top = ranked(frame[entry.method])
                close(r[entry.method+"_rank"], pred, "historical rank")
                close([entry.rho, entry.top20], [pred.corr(actual), (top*high).sum()/top.sum()],
                      "historical Spearman and tied quintile")
        for method, group_scores in s[s.variant == variant].groupby("method"):
            v = summaries.loc[(variant, method)]
            close([v.events, v.markets, v.rho, v.top20],
                  [len(group_scores), group_scores.n.sum(), group_scores.rho.mean(), group_scores.top20.mean()],
                  "historical summary")
    paired = csv("history_paired")
    v = paired.query("endpoint == 'raw' and threshold == .15 and variant == 'main' and metric == 'rho' "
                     "and method == 'network' and reference == 'dependence'").iloc[0]
    wide = s[s.variant == "main"].pivot(index=["year", "crop"], columns="method", values="rho")
    diff = wide.network-wide.dependence
    years = diff.groupby(level="year").agg(["sum", "size"]).to_numpy()
    draws = years[np.indices((5,)*5).reshape(5, -1).T].sum(axis=1)
    close([v.delta, v.low, v.high], [diff.mean(), *np.quantile(draws[:, 0]/draws[:, 1], [.025, .975])],
          "year block resampling")


def detailed_files():
    """Check all on-disk country paths, including rows for unaffected regions."""
    import pyarrow.parquet as pq
    area_rows = 0
    for crop in CROPS:
        links=csv("map_"+crop)
        p=aligned(csv("paths_"+crop),KEY,links.set_index(KEY).index)
        target=links.path_id.to_numpy()-1
        n=int(links.path_id.max())
        totals=np.zeros((n,2))
        checked=[]
        for b in pq.ParquetFile(OUT/f"regions_{crop}.parquet").iter_batches(batch_size=192*10*64):
            def values(name):
                return b.column(name).to_numpy().reshape(-1,10,192)
            ids=values("path_id")[:,0,0]-1
            require(np.all(values("path_id")==ids[:,None,None]+1),"mixed path ids")
            require(np.all(values("area_id")==np.arange(192)),"area order")
            require(np.all(values("t")==np.arange(1,11)[None,:,None]),"batch order")
            raw=values("raw_gap")
            close(raw,values("blocked")+values("displaced")-values("resale")-values("received"),
                  "regional allocation",1e-7)
            close(raw.sum(2).cumsum(1),values("stock").sum(2),"stock path",1e-6)
            totals[ids,0]=raw.sum((1,2))
            totals[ids,1]=values("terminal_gap").sum((1,2))
            checked.extend(ids.tolist())
            area_rows+=b.num_rows
        require(checked==list(range(n)) and set(target)==set(checked),"path map completeness")
        close(totals[target],p[["global_raw_t","global_terminal_t"]],"full regional totals",1e-6)
        orders=pd.read_parquet(OUT/f"trades_{crop}.parquet")
        require((orders.delivery<=orders.request+1e-7).all() and (orders.request<=orders.route+1e-7).all(),
                "route limits")
        q=orders.groupby(["path_id","t","seller_id"])
        require((q.delivery.sum()<=q.budget.first()+1e-7).all(),"supply limits")
    require(area_rows==8405760,"country-batch row count")
    require(len(csv("multi_groups"))==48*4*3*6,"multi-group size")
    require(len(csv("supp_windows"))==243,"monthly samples")
    coverage=csv("control_coverage")
    require(coverage.loc[coverage.group=="eligible_control","pairs"].tolist()==[0,0],"control sample")
    controls=pd.read_parquet(OUT/"floor_games.parquet").query("objective=='terminal'")
    for floor,n_cases,n_conflicts,over_tonne in [(1000,144,24,22),(10000,1038,193,182)]:
        table=controls[controls.floor==floor]
        n=table.query("regime=='NE'").set_index("case",verify_integrity=True)
        b=table.query("regime=='no'").set_index("case",verify_integrity=True).loc[n.index]
        require(len(n)==n_cases and n.solutions.min()>0 and n.profiles.max()==9,"disjoint games")
        require(n.no_all.sum()==n_conflicts and n.share_any.sum()==0,"disjoint conflicts")
        gain=(b.local-n.local_max)*(b.terminal_local_t/b.local)
        harm=(n.g_min-b.g)*(b.terminal_t/b.g)
        require((n.no_all.eq(True)&(gain>1)&(harm>1)).sum()==over_tonne,"disjoint tonnes")
    print("OK: 8,405,760 area-batches, order caps, group counts and extra evidence.")


def main():
    legacy()
    analytic()
    print("OK: 30 legacy rounds and 18 analytic menu tests.")
    sample = main_panel()
    impact(sample)
    print("OK: 742 cases, both references, all-pure conflict bounds and physical thresholds.")
    results = paths(sample)
    inventory(results)
    multi()
    print("OK: 2,203 pure cases by goal, 23 mixed candidates, stock, rolling and participation checks.")
    history()
    print("OK: 28 retrospective events, market ranks, quintile hits and late year blocks.")
    detailed_files()


if __name__ == "__main__":
    main()

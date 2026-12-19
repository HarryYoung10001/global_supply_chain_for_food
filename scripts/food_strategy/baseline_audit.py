"""Audit the legacy Brazil -> China soybean shock without importing its solver.

Run from the project root with Python 3.12, pandas, NumPy, SciPy and pyarrow.
Only outputs/food_strategy/audit_* files are written.  This reproduces three
old, repeated-response scenarios. It does not implement the new order game.
"""
from pathlib import Path
import csv
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.io import mmread


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data/fabio_2013/input"
OLD = ROOT / "outputs/food_robustness/integrated"
OUT = ROOT / "outputs/food_strategy"
SELLER, BUYER, SOY, PORK = 22, 37, 106, 76
N_AREAS, N_ITEMS, N_ROUNDS = 192, 125, 10
TARGET = np.arange(SOY, N_AREAS * N_ITEMS, N_ITEMS)
END = np.arange(PORK, N_AREAS * N_ITEMS, N_ITEMS)
MODES = {6030: "active", 6031: "passive", 6037: "no_buy"}
ATOL = 2e-6
RTOL = 1e-9


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def equal(actual, expected, label):
    np.testing.assert_allclose(actual, expected, rtol=RTOL, atol=ATOL,
                               equal_nan=False, err_msg=label)
    return float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify_files():
    manifest = json.loads((OLD / "manifest.json").read_text(encoding="utf-8"))["sha256"]
    names = ["scenarios.parquet", "rounds_case.parquet", "cases.csv",
             "results.parquet", "validation_summary.csv", "paper.md"]
    names += [f"ledger/{what}_{sid}.parquet" for sid in (6030, 6031)
              for what in ("nodes", "flows")]
    paths = [OLD / name for name in names]
    paths += [ROOT / "scripts/food_integrated" / name
              for name in ("engine.py", "experiments.py", "analysis.py")]
    hashes = {p.relative_to(ROOT).as_posix(): sha256(p) for p in paths}
    for k, h in hashes.items():
        check(manifest[k] == h, f"Legacy file changed: {k}")
    papers = {}
    with (ROOT / "papers/catalog.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["id"] in {"P15", "P19", "P20", "P49"}:
                path = ROOT / "papers" / r["local_file"]
                check(sha256(path) == r["sha256"], f"Catalog hash mismatch: {path}")
                papers[r["id"]] = [r["local_file"], r["sha256"]]
    check(len(papers) == 4, "Missing papers")
    raw = sorted(INPUT.glob("sparse_*.mtx")) + sorted(INPUT.glob("*-index.csv"))
    raw.append(ROOT / "reference/food/43016_2023_771_MOESM1_ESM.pdf")
    return {"matched_legacy_manifest": hashes, "matched_paper_catalog": papers,
            "current_input_hashes": {p.relative_to(ROOT).as_posix(): sha256(p) for p in raw}}


def read_inputs():
    def labels(key):
        with (INPUT / f"{key}-index.csv").open(encoding="utf-8") as f:
            return [r[0] for r in csv.reader(f, delimiter="\t")]

    areas = labels("country")
    items = labels("item")
    check((areas[SELLER], areas[BUYER], items[SOY], items[PORK]) ==
          ("Brazil", "China, mainland", "Soyabeans", "Pigmeat"), "Code mismatch")
    check((len(areas), len(items)) == (N_AREAS, N_ITEMS), "Dimensions changed")
    tables = {}
    for key in ("alpha", "nu", "trade", "beta", "x0", "eta_exp", "eta_prod", "startstock"):
        m = mmread(INPUT / f"sparse_{key}.mtx").tocsr()
        tables[key] = m if m.shape[1] > 1 else m.toarray().ravel()
    tables["external"] = np.asarray(tables["beta"].sum(axis=1)).ravel()
    tables["routes"] = tables["trade"][TARGET][:, TARGET].toarray().T
    return tables, areas


def apportion(weights, ceilings, quantity):
    """Solve sum min(ceiling_i, lambda * weight_i) = feasible volume.

    Single-buyer/single-reseller case. Direct bisection is independent of
    engine.match's iterative reallocation. A zero weight receives nothing.
    """
    cap = np.where(weights > 0, np.maximum(ceilings, 0), 0.0)
    if quantity <= 0 or not np.any(cap):
        return np.zeros_like(cap)
    if quantity >= cap.sum():
        return cap
    use = cap > 0
    low = 0.0
    high = float((cap[use] / weights[use]).max())
    for _ in range(90):
        mid = (low + high) / 2
        if np.minimum(cap, mid * weights).sum() < quantity:
            low = mid
        else:
            high = mid
    result = np.minimum(cap, high * weights)
    equal(result.sum(), quantity, "Capped split")
    return result


def changes(q, before, domestic, opening, sid):
    """Order, diversion, resale and carryover on the only affected product.

    q has seller rows and buyer columns. Only Brazil has blocked inventory.
    Only mainland China may initiate a direct replacement order. Under this
    design no same-round resale from Brazil to the blocked buyer is possible.
    """
    s, b = SELLER, BUYER
    block = np.zeros_like(q)
    block[s, b] = .20 * q[s, b]
    held = block[s, b]
    pool = q.copy()
    pool[s, :] = 0
    pool[:, b] = 0
    other = pool.sum(axis=1)
    buy = np.zeros_like(q)
    if sid == 6030:
        buy[:, b] = apportion(q[:, b], .1 * np.minimum(q[:, b], other), held)
    lost = pool * np.divide(buy[:, b], other, out=np.zeros_like(other), where=other > 0)[:, None]
    equal(lost.sum(axis=1), buy.sum(axis=1), "Rerouted units by seller")
    displaced = lost.sum(axis=0) * domestic
    limit = .1 * q[s, :]
    limit[b] = 0
    sale = np.zeros_like(q)
    if sid != 6031:
        sale[s] = apportion(displaced, np.minimum(displaced, limit), held)

    # Old stocks can relieve existing shortfalls, not only this round's diversion.
    remaining = np.maximum(0, displaced - sale[s])
    remaining[b] = max(0.0, held - buy[:, b].sum())
    residual = np.maximum(remaining, before * domestic + (lost - buy - sale).sum(axis=0))
    home = min(opening, residual[s]) if sid != 6031 else 0.0
    residual[s] -= home
    old = np.zeros_like(q)
    if sid != 6031:
        old[s] = apportion(residual, np.minimum(residual, limit - sale[s]), opening - home)
    parked = max(0.0, held - sale[s].sum())
    closing = opening + parked - home - old.sum()
    actual = q - block + buy - lost + sale + old
    equal(actual.sum() + closing + home, q.sum() + opening, "All shipments and stock")
    check(min(actual.min(), closing) >= -ATOL, "Negative shipments or stock")
    check(home + old.sum() <= opening + ATOL, "Current cargo used as old stock")
    moves = dict(plan=q, actual=actual, blocked=block, buy=buy, lost=lost, sale=sale, old=old)
    return moves, home, parked, closing


def row_check(ledger, sid, t, data, moves, shock, q0, current, u0, u, output, imports):
    errors = {}
    if not ledger:
        return errors
    raw, flows = ledger
    part = raw.loc[raw["round"] == t].sort_values("area")
    check(part.area.tolist() == list(range(N_AREAS)), "Missing product positions")
    check(set(part.unit) == {"tonne"}, "Wrong physical unit")
    for col, a in dict(baseline=q0, shocked=current, U0=u0, U=u, production=output,
                       imports=imports, opening=data["stock_open_t"] * shock,
                       closing=data["stock_close_t"] * shock).items():
        errors[col] = equal(part[col], a, f"Location ledger {sid}/{t}/{col}")
    f = flows[flows["round"] == t]
    check(not f.duplicated(["seller", "buyer"]).any(), "Duplicate route")
    for col, array in moves.items():
        # The old ledger stores only routes on which something changed.
        if col in ("plan", "actual"):
            errors[col] = equal(f[col], array[f.seller, f.buyer], f"Flows {sid}/{t}/{col}")
        else:
            saved = np.zeros_like(array)
            saved[f.seller, f.buyer] = f[col]
            errors[col] = equal(saved, array, f"Route changes {sid}/{t}/{col}")
    return errors

def simulate_one(sid, tables, areas):
    ledgers = None
    if sid in (6030, 6031):
        nodes = pd.read_parquet(OLD / f"ledger/nodes_{sid}.parquet")
        flows = pd.read_parquet(OLD / f"ledger/flows_{sid}.parquet")
        ledgers = nodes[nodes.item == SOY], flows
    x = x0 = tables["x0"]
    export = tables["eta_exp"]
    domestic = 1 - export[TARGET]
    seller_mask = np.arange(N_AREAS) == SELLER
    buyer_mask = np.arange(N_AREAS) == BUYER
    opening = 0.0
    rows, country_rows, errors = [], [], []

    def step(last, t):
        inputs = tables["nu"] @ (last * tables["eta_prod"])
        production = tables["alpha"] @ inputs + tables["external"]
        imports = tables["trade"] @ (last * export)
        total = production + imports + (tables["startstock"] if t == 1 else 0)
        return total, production, imports

    for t in range(1, N_ROUNDS + 1):
        x0, production0, imports0 = step(x0, t)
        plans = (x[TARGET] * export[TARGET])[:, None] * tables["routes"]
        next_x, production, imports = step(x, t)
        moves, home, parked, closing = changes(
            plans, x0[TARGET] - next_x[TARGET], domestic, opening, sid)
        received = moves["actual"].sum(axis=0)
        next_x[TARGET] += received - imports[TARGET] + home * seller_mask
        x = next_x
        u0, u = x0[TARGET] * domestic, x[TARGET] * domestic
        gap = np.maximum(u0 - u, 0.0)
        extra = np.maximum(u - u0, 0.0)
        pork_gap = np.maximum((x0[END] - x[END]) * (1 - export[END]), 0.0)
        row = dict(scenario_id=sid, name=MODES[sid], round=t,
                   buyer_t=gap[BUYER], buyer_rate=gap[BUYER] / u0[BUYER],
                   buyer_baseline_t=u0[BUYER], others_t=gap[~buyer_mask].sum(),
                   brazil_t=gap[SELLER], third_excl_brazil_t=gap[~(buyer_mask | seller_mask)].sum(),
                   world_gap_t=gap.sum(), world_net_t=(u - u0).sum(),
                   world_extra_t=extra.sum(), world_baseline_t=u0.sum(),
                   production_delta_t=(production[TARGET] - production0[TARGET]).sum(),
                   imports_delta_t=(received - imports0[TARGET]).sum(),
                   reserved_delta_t=((x[TARGET] - x0[TARGET]) * export[TARGET]).sum(),
                   release_home_t=home, release_export_t=moves["old"].sum(),
                   world_rate=gap.sum() / u0.sum(), blocked_t=moves["blocked"].sum(),
                   buy_t=moves["buy"].sum(), lost_t=moves["lost"].sum(), sale_t=moves["sale"].sum(),
                   stock_open_t=opening, parked_t=parked, release_t=home + moves["old"].sum(),
                   stock_close_t=closing, buyer_pork_t=pork_gap[BUYER],
                   world_pork_t=pork_gap.sum(),
                   buyer_pork_rate=pork_gap[BUYER] / (x0[END[BUYER]] * (1 - export[END[BUYER]])))
        equal(row["world_gap_t"] + row["world_net_t"], row["world_extra_t"], "Signed change")
        equal(row["production_delta_t"] + row["imports_delta_t"] + home
              - row["reserved_delta_t"], row["world_net_t"], "Domestic-use account")
        equal(row["buyer_t"] + row["others_t"], row["world_gap_t"], "No double counting")
        errors.append(row_check(ledgers, sid, t, row, moves, seller_mask, x0[TARGET],
                                x[TARGET], u0, u, production[TARGET], received))
        rows.append(row)
        country_rows.append(pd.DataFrame(dict(scenario_id=sid, round=t, area_id=np.arange(N_AREAS),
                                              area=areas, baseline_t=u0, available_t=u, gap_t=gap,
                                              net_t=u - u0, pork_gap_t=pork_gap)))
        opening = closing
    return pd.DataFrame(rows), pd.concat(country_rows), max(
        (v for r in errors for v in r.values()), default=None)


def audit_rounds(tables, areas):
    scenarios = pd.read_parquet(OLD / "scenarios.parquet").set_index("scenario_id")
    original = pd.read_parquet(OLD / "rounds_case.parquet")
    final = pd.read_parquet(OLD / "results.parquet").set_index("scenario_id")
    cases = pd.read_csv(OLD / "cases.csv").set_index("scenario_id")
    field_map = {
        "blocked": "blocked_t", "buy": "buy_t", "lost": "lost_t", "sale": "sale_t",
        "release": "release_t", "parked": "parked_t", "stock_open": "stock_open_t",
        "stock_close": "stock_close_t", "buyer": "buyer_rate", "others": "others_t",
        "gap": "world_gap_t", "net": "world_net_t", "raw": "world_rate",
        "raw_base": "world_baseline_t", "terminal_gap": "world_pork_t",
        "china_terminal": "buyer_pork_rate",
    }
    checks, all_rounds, all_countries = {}, [], []
    for sid, name in MODES.items():
        config = scenarios.loc[sid]
        options = json.loads(config.options)
        check(config["name"] == name and config.group == "case" and config.kind == "A"
              and config.crop == "soy" and not config.pulse and config.cut == .2
              and options["hits"] == [[SELLER, BUYER, .2]], f"Config mismatch {sid}")
        check(options.get("order", .1) == (.1 if sid == 6030 else 0)
              and options.get("release", True) == (sid != 6031)
              and options.get("resell", .1) == (0 if sid == 6031 else .1), "Mechanism mismatch")
        old = original[original.scenario_id == sid].sort_values("round").reset_index(drop=True)
        check(old["round"].tolist() == list(range(1, N_ROUNDS + 1)), "Expected ten rounds")
        independent, countries, ledger_error = simulate_one(sid, tables, areas)
        errs = {}
        for field, target in field_map.items():
            errs[field] = equal(independent[target], old[field], f"Round series {sid}/{field}")
            for summary in (final, cases):
                equal(summary.at[sid, field], old[field].iat[-1], f"Endpoint {sid}/{field}")
        # The archived buyer field is a fraction. Recover tonnes independently.
        errs["buyer_t"] = equal(independent.buyer_t, old.gap - old.others, "Buyer's tonnes")
        equal(old.buyer * independent.buyer_baseline_t, independent.buyer_t, "Rate times base")
        equal(old.cumulative, old.blocked.cumsum(), "Repeated direct loss")
        equal(final.at[sid, "buyer_avg"], old.buyer.mean(), "Average over ten baseline rates")
        equal(cases.at[sid, "gap_avg"], old.gap.mean(), "Average over ten world gaps")
        # Use the archived series for the reported quantities wherever available.
        for field, target in field_map.items():
            independent[target] = old[field]
        independent["buyer_t"] = old.gap - old.others
        checks[sid] = dict(round_max_abs_errors=errs, ledger_max_abs_error=ledger_error)
        all_rounds.append(independent)
        all_countries.append(countries)
    rows = pd.concat(all_rounds, ignore_index=True)
    equal(rows.loc[rows["round"] == 1, "blocked_t"], rows.blocked_t.iat[0], "Initial shock")
    return rows, pd.concat(all_countries, ignore_index=True), checks


def summaries(rows):
    fields = [k for k in rows if k not in {"name", "scenario_id", "round"}]
    sections = []
    for sid, f in rows.groupby("scenario_id"):
        for label, w in (("mean_1_10", f), ("round_10", f.tail(1)), ("round_1", f.head(1))):
            sections.append(dict(scenario_id=sid, name=MODES[sid], window=label,
                                 **w[fields].mean().to_dict()))
    summary = pd.DataFrame(sections)
    changes = []
    for label, group in summary.groupby("window", sort=False):
        frame = group.set_index("scenario_id")
        for treatment, control in ((6030, 6037), (6030, 6031), (6037, 6031)):
            x = frame.loc[treatment, fields] - frame.loc[control, fields]
            relief, shift = -x.buyer_t, x.others_t
            equal(shift - relief, x.world_gap_t, "Relief and outside losses")
            equal(x.production_delta_t + x.imports_delta_t + x.release_home_t
                  - x.reserved_delta_t, x.world_net_t, "Difference in domestic-use accounts")
            changes.append(dict(treatment=treatment, control=control, window=label,
                                buyer_relief_t=relief, others_change_t=shift,
                                brazil_change_t=x.brazil_t, third_excl_brazil_change_t=x.third_excl_brazil_t,
                                world_gap_change_t=x.world_gap_t, world_net_change_t=x.world_net_t,
                                production_change_t=x.production_delta_t,
                                imports_change_t=x.imports_delta_t, release_home_change_t=x.release_home_t,
                                reserved_change_t=x.reserved_delta_t,
                                shift_per_relief=shift / relief if relief > ATOL else np.nan,
                                transfer=relief > ATOL and shift > ATOL,
                                conflict=relief > ATOL and x.world_gap_t > ATOL,
                                blocked_change_t=x.blocked_t, buyer_pork_relief_t=-x.buyer_pork_t,
                                world_pork_gap_change_t=x.world_pork_t))
    return summary, pd.DataFrame(changes)


def run():
    evidence = verify_files()
    data, areas = read_inputs()
    rows, countries, checks = audit_rounds(data, areas)
    summary, differences = summaries(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    exports = {"rounds": rows, "locations": countries, "summary": summary,
               "comparisons": differences}
    evidence.update(checks=checks, atol=ATOL, rtol=RTOL, rounds=len(rows),
                    country_rows=len(countries), output_hashes={})
    for key, frame in exports.items():
        file = OUT / f"audit_{key}.csv"
        frame.to_csv(file, index=False, encoding="utf-8-sig")
        evidence["output_hashes"][file.name] = sha256(file)
    (OUT / "audit_checks.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8")
    print(f"Checked {len(rows)} old scenario-rounds and {len(countries)} location-rounds.")
    print(differences[["treatment", "control", "window", "buyer_relief_t",
                       "others_change_t", "world_gap_change_t"]].round(3).to_string(index=False))


if __name__ == "__main__":
    run()

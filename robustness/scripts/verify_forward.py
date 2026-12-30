"""Independent forward audit of source and route interventions on FABIO v2.

This script reads only local annual PSUT data and selected loss predictions.
It uses physical input and output shortfalls, not the main backward solver.
All deficits are relative to the original baseline, even on restricted paths.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import rdata
from scipy.sparse import csc_matrix


PROJECT = Path(__file__).resolve().parents[1]
RAW = PROJECT.parent / "data" / "fabio_v2_beta" / "raw"
MEASURES = ("D", "T", "P", "F", "B1", "H1")
SHOCK = 0.20


def read_rds(name, years):
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Missing constructor.*")
        raw = rdata.read_rds(RAW / f"{name}.rds")
    return {year: raw[str(year)] for year in years}


def matrix(entry, nrow, ncol):
    assert tuple(entry.Dim) == (nrow, ncol)
    result = csc_matrix((entry.x, entry.i, entry.p), shape=(nrow, ncol), copy=True)
    result.check_format(full_check=True)
    result.eliminate_zeros()
    assert np.isfinite(result.data).all()
    return result


def fractional_loss(tonnes_or_animals, baseline):
    return np.divide(
        tonnes_or_animals,
        baseline[:, None],
        out=np.zeros_like(tonnes_or_animals),
        where=baseline[:, None] > 0,
    )


def evaluate(cases, use, supply, demand):
    """Propagate one column per shock, starting from zero endogenous loss."""
    io = pd.read_csv(RAW / "io_labels.csv")
    su = pd.read_csv(RAW / "su_labels.csv")
    fd = pd.read_csv(RAW / "fd_labels.csv")
    regions = pd.Index(fd.loc[fd.fd == "food", "iso3c"])
    assert regions.is_unique
    np.testing.assert_array_equal(demand.Dimnames[0], io.iso3c + "_" + io.comm_code)
    np.testing.assert_array_equal(demand.Dimnames[1], fd.iso3c + "_" + fd.fd)
    item_country = regions.get_indexer(io.iso3c)
    process_country = regions.get_indexer(su.iso3c)
    assert item_country.min() >= 0 and process_country.min() >= 0
    harvest = su.proc_code.str[1:].astype(int)
    process = ~((harvest <= 62) | (harvest == 120)).to_numpy()
    product = io.comm_code.str[1:].astype(int)
    endogenous = ((product > 62) & (product != 123)).to_numpy()

    u = matrix(use, len(io), len(su))[:, process]
    s = matrix(supply, len(su), len(io))
    y = matrix(demand, len(io), len(fd))[:, fd.fd.to_numpy() == "food"]
    assert min(u.min(), s.min(), y.min()) >= 0
    assert s[process][:, ~endogenous].nnz == 0
    assert s[~process][:, endogenous].nnz == 0
    rows, cols = s.nonzero()
    assert np.array_equal(process_country[rows], item_country[cols])
    assert (io.unit.to_numpy()[np.unique(y.nonzero()[0])] == "tonnes").all()
    units = pd.factorize(io.unit)[0]
    rows, cols = u.nonzero()
    # A single process must never add input tonnes and headcounts.
    assert len(np.unique(10 * cols.astype(np.int64) + units[rows])) == len(np.unique(cols))
    assert units.min() >= 0 and units.max() < 10

    index = pd.MultiIndex.from_frame(io[["iso3c", "comm_code"]])
    source = index.get_indexer(list(zip(cases.origin, cases["product"])))
    assert (source >= 0).all() and (product.to_numpy()[source] <= 62).all()
    home = item_country[source]
    dest = regions.get_indexer(cases.destination)
    is_node = cases.destination.to_numpy() == "ALL"
    assert np.all((dest >= 0) == ~is_node)
    assert np.all(dest != home)
    p_country = process_country[process]
    i_country = item_country[endogenous]

    # Apply the cut once, directly to the chosen primary item's dispatches.
    outlet = SHOCK * y[source].toarray()
    outlet *= is_node[:, None] | (np.arange(len(regions)) == dest[:, None])
    direct = outlet.sum(axis=1)
    direct_home = outlet[np.arange(len(source)), home]
    injection = SHOCK * u[source].T.toarray()
    injection *= is_node | (p_country[:, None] == dest)
    local_injection = injection * (p_country[:, None] == home)
    cross_injection = injection - local_injection

    # Keep denominators BEFORE filtering foreign inputs. A domestic calculation
    # cannot reassign missing foreign orders to a domestic source.
    use_base = u.sum(axis=0).A1
    production = s[process][:, endogenous].T.tocsr()
    supply_base = production.sum(axis=1).A1
    use_next = u[endogenous].T.tocsr()
    r, c = use_next.nonzero()
    local_use = use_next.multiply(
        csc_matrix((p_country[r] == i_country[c], (r, c)), shape=use_next.shape)
    ).tocsr()
    local_use.eliminate_zeros()
    foreign_use = use_next - local_use
    food = y[endogenous].tocsr()
    food_all = food.sum(axis=1).A1
    food_home = food[np.arange(len(i_country)), i_country].A1

    def produce(shortage):
        lost_inputs = fractional_loss(shortage, use_base)
        assert lost_inputs.min() >= -1e-13 and lost_inputs.max() <= SHOCK + 1e-12
        return fractional_loss(production @ lost_inputs, supply_base)

    all_paths = np.zeros((len(i_country), len(source)))
    domestic = np.zeros_like(all_paths)
    once = np.zeros_like(all_paths)
    for iteration in range(1, 1001):
        new_all = produce(injection + use_next @ all_paths)
        new_home = produce(local_injection + local_use @ domestic)
        new_once = produce(cross_injection + foreign_use @ domestic + local_use @ once)
        if iteration == 1:
            one_process = direct + food_all @ new_all
        assert np.max(new_home + new_once - new_all) < 1e-12
        steps = (new_all - all_paths, new_home - domestic, new_once - once)
        assert min(step.min() for step in steps) >= -1e-13
        all_paths, domestic, once = new_all, new_home, new_once
        if max(step.max() for step in steps) < 1e-15:
            break
    else:
        raise ArithmeticError("Forward loss fractions did not converge.")

    # A foreign final shipment consumes one border crossing, no process.
    full = direct + food_all @ all_paths
    one_border = direct + food_all @ domestic + food_home @ once
    domestic_only = direct_home + food_home @ domestic
    assert np.all(full <= SHOCK * y.sum() + 1e-6)
    assert np.all(domestic_only + direct - direct_home <= one_border + 1e-6)
    assert np.all(np.maximum(one_process, one_border) <= full + 1e-6)
    return pd.DataFrame(dict(D=direct_home, T=direct, P=domestic_only, F=full,
                             B1=one_border, H1=one_process), index=cases.index), iteration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=PROJECT / "results" / "audit_cases.csv")
    args = parser.parse_args()
    cases = pd.read_csv(args.cases)
    keys = ["year", "origin", "product", "destination"]
    assert len(cases) and cases[keys].notna().all().all()
    assert not cases.duplicated(keys).any()
    years = sorted(cases.year.unique())
    use, supply, demand = (read_rds(name, years) for name in ("mr_use", "mr_sup_mass", "Y"))
    max_error = 0.0
    checks = 0
    for year, rows in cases.groupby("year"):
        actual, steps = evaluate(rows, use[year], supply[year], demand[year])
        nodes = rows.destination == "ALL"
        assert rows.loc[nodes, list(MEASURES)].notna().all().all()
        assert rows.F.notna().all()
        for key in MEASURES:
            selected = nodes if key != "F" else rows.F.notna()
            if not selected.any():
                continue
            observed = actual.loc[selected, key].to_numpy()
            predicted = rows.loc[selected, key].to_numpy(dtype=float)
            assert np.isfinite(predicted).all() and np.isfinite(observed).all()
            np.testing.assert_allclose(observed, predicted, atol=0.01, rtol=1e-8,
                                       err_msg=f"{year}, loss measure {key}")
            max_error = max(max_error, np.abs(observed - predicted).max())
            checks += len(observed)
        print(f"{year}: {nodes.sum()} sources, {(~nodes).sum()} routes, {steps} iterations")
    print(f"PASS: {checks} forward comparisons. Maximum absolute error {max_error:.6g} t.")


if __name__ == "__main__":
    main()

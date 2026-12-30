"""Run all annual shocks locally. See ../README.md for estimands and assumptions."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import time

import numpy as np
import pandas as pd

import buffer
from network import OUT, YEARS, MODELS, Year, load_tables

CUT = .20
SPECS = ("volume", "equal_input", "attenuated")


def audit_draw(nodes, links, year):
    rng = np.random.default_rng(year)
    pool = nodes[(nodes.spec == "tonnes") & (nodes.origin != "ROW") & (nodes.F > 0)].copy()
    pool["mixed"] = pool.F - pool.A
    pool["tail"] = pool.F - pool.B1
    pool["long"] = pool.F - pool.H2
    picks = [pool.nlargest(1, f) for f in ["F","mixed","tail","long"]]
    picks.append(pool[pool.F >= 10000].sample(n=6, random_state=rng))
    frame = pd.concat(picks).drop_duplicates(["origin","product"]).copy()
    frame["destination"] = "ALL"
    cases = ["origin", "product", "destination"]
    cols = ["D","T","P","F","B1","H1"]
    e = links.query("q >= 10000 and F > 0 and origin != 'ROW' and destination != 'ROW'")
    select = pd.concat([e.nlargest(1,"F"),e.assign(tail=e.F-e.P).nlargest(1,"tail"),
                        e.sample(n=4,random_state=rng)]).drop_duplicates(cases)
    combined = pd.concat([frame[cases+cols],select[cases+["F"]]],ignore_index=True)
    combined[cols] *= CUT
    return combined.assign(year=year)


def run(years, out):
    out.mkdir(parents=True, exist_ok=True)
    tables = load_tables()
    links, cases, diagnostics, sources, routes = [], [], [], [], []
    for year in years:
        start = time.time()
        net = Year(year, tables)
        for spec in SPECS:
            nodes, e = net.simulate(spec)
            keep = nodes.q > 0
            assert nodes.loc[~keep, "F"].sum() < .001
            sources.append(nodes.loc[keep].copy())
            if e is None:
                continue
            links.append(buffer.summarize(e, year, net.total))
            if year in (2010, 2017, 2023):
                cases.append(audit_draw(nodes, e, year))
            # Only qualified links are retained. Substitute capacity uses ALL positive foreign links.
            imports = e.groupby(["product", "destination"]).q.transform("sum")
            e["alt_ratio"] = ((imports-e.q)/e.q).clip(lower=0)
            eligible = e.query("q >= 10000 and origin != 'ROW' and destination != 'ROW'").copy()
            net.info.update(eligible_edges=len(eligible), eligible_q=eligible.q.sum(),
                            eligible_food=eligible.F.sum())
            routes.append(eligible.assign(year=year))
        diagnostics.append(net.info)
        print(f"{year}: {net.info['foreign_edges']} foreign routes, "
              f"{net.info['eligible_edges']} retained. {time.time()-start:.1f}s", flush=True)
    stats = pd.concat(links,ignore_index=True)
    assert np.allclose(stats.query('delta == 1 or `lambda` == 0').capture_cut.dropna(), 1)
    stats.to_csv(out/"edge_stress.csv",index=False)
    pd.DataFrame(diagnostics).to_csv(out/"coverage.csv", index=False)
    if cases:
        pd.concat(cases,ignore_index=True).to_csv(out/"audit_cases.csv", index=False)
    # Restricted intermediate scores: never publish, even if files are small.
    for name, frames in [("nodes",sources), ("routes",routes)]:
        pd.concat(frames,ignore_index=True).to_parquet(out/f"{name}.parquet", index=False)
    print("Done.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, choices=YEARS, help="Single year in a separate scratch folder")
    args = parser.parse_args()
    run([args.year] if args.year else YEARS, OUT / str(args.year) if args.year else OUT)

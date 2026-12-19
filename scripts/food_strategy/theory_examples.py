"""Exact checks of the small one-shot procurement game (stages III and IV).

Run with Python 3.10+ from any directory. Standard library only.
All arithmetic used in the tests and comparisons is rational. CSV displays
decimal approximations for convenience. No files outside theory* are written.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path


OUT = Path(__file__).resolve().parents[2] / "outputs" / "food_strategy"
TARGETS = ("raw", "production", "terminal")
GROUPS = ("A", "B", "C", "D", "E", "AB", "CDE", "WORLD")
MEMBERS = ("A", "B", "C", "D", "E", "AB", "CDE", "ABCDE")
INDEX = {label: tuple("ABCDE".index(k) for k in members)
         for label, members in zip(GROUPS, MEMBERS)}
ZERO = (F(0), F(0))
NO_BUY = (ZERO, ZERO)
SHARE = ((F(4, 5), F(1, 5)), (F(4, 5), F(1, 5)))


@dataclass(frozen=True)
class Model:
    # A and B each have a missing delivery of 1 tonne, independently of orders.
    capacity: F = F(1)
    alt: tuple = (F(1, 5), F(3, 5))
    resale: tuple = (F(1, 4), F(1, 2), F(1, 10))
    theta: tuple = (F(2, 5), F(1, 5), F(2, 5), F(1, 10), F(1, 2))
    feedback: F = F(2, 3)  # E exports this share of its finished product to B.


BASE = Model()


def fill(x, capacity):
    """Equal objective shortages: capped equal awards, no resubmission."""
    half = capacity / 2
    if sum(x) <= capacity:
        return x
    if min(x) >= half:
        return half, half
    return (x[0], capacity - x[0]) if x[0] < half else (capacity - x[1], x[1])


def settle(orders, model=BASE):
    """Return a trace with physical losses over the entire observation window."""
    x, y = zip(*orders)
    assert all(u >= 0 and 0 <= v <= b and u + v <= 1
               for (u, v), b in zip(orders, model.alt))
    q = fill(x, model.capacity)
    assert all(q[i] == min(x[i], max(model.capacity / 2, model.capacity - x[1-i]))
               for i in (0, 1))
    displaced = (sum(q), *y)
    assert sum(q) == min(sum(x), model.capacity)
    compensation = tuple(z * r for z, r in zip(displaced, model.resale))
    held = 2 - sum(compensation)
    losses = (1 - q[0] - y[0], 1 - q[1] - y[1],
              *(v - s for v, s in zip(displaced, compensation)))
    assert min(losses) >= 0 and sum(losses) == held
    output = tuple(t * g for t, g in zip(model.theta, losses))
    feedback = model.feedback * output[4]
    terminal = (output[0], output[1] + feedback, output[2],
                output[3], output[4] - feedback)
    assert min(terminal) >= 0 and sum(output) == sum(terminal)
    return dict(orders=orders, q=q, y=y, displaced=displaced, resale=compensation,
                held=held, raw=losses, production=output, terminal=terminal, late=feedback)


def retry_private(orders, model=BASE):
    """After exhaustion of the common pool, top up using remaining private room.

    This diagnostic changes the one-shot procedure, never the feasible amounts.
    Re-express final commitments as exact requests. It is not a second shock.
    """
    t = settle(orders, model)
    q = t["q"]
    assert sum(q) == model.capacity
    y = tuple(min(b, 1 - v) for b, v in zip(model.alt, q))
    assert all(new >= old for new, old in zip(y, t["y"]))
    return settle(tuple(zip(q, y)), model)


def baseline(model, target):
    if target == "raw":
        return (F(10),) * 5
    v = [10 * r for r in model.theta]
    if target == "terminal":
        v[1] += model.feedback * v[4]
        v[4] *= 1 - model.feedback
    return tuple(v)


def total(values, group):
    return sum(values[j] for j in INDEX[group])


def mean_rate(t, target, group, model=BASE, horizon=10):
    """Each pulse is included once. The two production stage rates coincide."""
    assert horizon >= 4
    return total(t[target], group) / (horizon * total(baseline(model, target), group))


def menu(b, step):
    return [(F(x, step), F(y, step)) for x in range(step + 1)
            for y in range(min(step - x, int(b * step)) + 1)]


def exact_game(model, step):
    """Enumerate actions, then all unilateral deviations for each player."""
    choices = [menu(b, step) for b in model.alt]
    profiles = {(a, b): settle((a, b), model) for a, b in product(*choices)}
    groups = ("A", "B", "AB", "WORLD")
    solved, br = {}, {}
    for objective in TARGETS:
        loss = {p: {g: total(t[objective], g) for g in groups} for p, t in profiles.items()}
        br[objective] = [
            {opp: min(loss[(me, opp) if j == 0 else (opp, me)][groups[j]]
                      for me in choices[j]) for opp in choices[1-j]}
            for j in range(2)
        ]
        def is_ne(p):
            return all(loss[p][groups[j]] == br[objective][j][p[1-j]] for j in range(2))
        solved[objective, "NE"] = [p for p in profiles if is_ne(p)]
        for label, group in [("joint", "AB"), ("global", "WORLD")]:
            best = min(z[group] for z in loss.values())
            solved[objective, label] = [p for p in profiles if loss[p][group] == best]
        assert solved[objective, "NE"]
    return profiles, solved, br


def continuous_deviations(t, target):
    """Exact one-player regret in the base continuous game, in physical units."""
    orders = t["orders"]
    gain = []
    for j in (0, 1):
        cap = max(F(1, 2), 1 - orders[1-j][0])
        best_fill = min(F(1), cap + BASE.alt[j])
        if target == "terminal" and j == 1:
            best_fill = cap
        best_loss = (1 - best_fill) * (1 if target == "raw" else BASE.theta[j])
        gain.append(t[target][j] - best_loss)
    assert min(gain) >= 0
    return tuple(gain)


def in_solution(t, goal, institution):
    """Analytic predicates in the manuscript. All variables are fractions."""
    a, b = t["q"]
    u, v = t["y"]
    if institution == "NE":
        if goal == "terminal":
            return a == b == F(1, 2) and u == F(1, 5) and v == 0
        return (F(2, 5) <= b <= F(1, 2) and a == 1 - b and
                u == F(1, 5) and v == 1-b)
    if goal == "raw":
        return a + b == 1 and (u, v) == BASE.alt
    if institution == "global":
        return (a, b, u, v) == (F(4, 5), 0, F(1, 5), 0)
    return (a, b, u, v) == (F(4, 5), F(1, 5), F(1, 5),
                            F(3, 5) if goal == "production" else 0)


def class_label(local, world):
    # Inputs are losses under policy minus losses under comparator.
    if local >= 0:
        return "no_strict_local_gain"
    return "conflict" if world > 0 else "pure_transfer" if world == 0 else "world_gain"


def trace_fields(t):
    (xa, ya), (xb, yb) = t["orders"]
    return dict(xA=xa, yA=ya, xB=xb, yB=yb, qA=t["q"][0], qB=t["q"][1],
                displaced_C=t["displaced"][0], displaced_D=ya, displaced_E=yb,
                resale_C=t["resale"][0], resale_D=t["resale"][1], resale_E=t["resale"][2],
                new_stock=t["held"], raw_net=-t["held"], terminal_E_to_B_loss=t["late"])


def report(profiles, solved, br, step):
    references = {"none": settle(NO_BUY), "share": settle(SHARE)}
    detail, summary, regions = [], [], []
    all_sets = {("baseline", k): [v["orders"]] for k, v in references.items()}
    all_sets.update(solved)
    for (target, inst), keys in all_sets.items():
        traces = [profiles[k] for k in keys]
        n_fills = len({(t["q"], t["y"]) for t in traces})
        for endpoint, group in product(TARGETS, GROUPS):
            amounts = [total(t[endpoint], group) for t in traces]
            rates = [mean_rate(t, endpoint, group) for t in traces]
            regions.append(dict(goal=target, regime=inst, outcome=endpoint, group=group,
                                min_t=min(amounts), max_t=max(amounts),
                                min_avg_rate=min(rates), max_avg_rate=max(rates)))
        for t in traces:
            fields = dict(goal=target, regime=inst, **trace_fields(t))
            if target != "baseline":
                p = t["orders"]
                for j, k in enumerate(("A", "B")):
                    fields["grid_regret_"+k] = t[target][j] - br[target][j][p[1-j]]
                    fields["continuous_regret_"+k] = continuous_deviations(t, target)[j]
            else:
                for k in ("A", "B"):
                    fields["grid_regret_"+k] = fields["continuous_regret_"+k] = ""
            for endpoint, group in product(TARGETS, GROUPS):
                fields[f"{endpoint}_{group}"] = total(t[endpoint], group)
                fields[f"mean_{endpoint}_{group}"] = mean_rate(t, endpoint, group)
            for group in ("AB", "WORLD"):
                equal = sum(mean_rate(t, "production", MEMBERS[j]) for j in INDEX[group])
                fields[f"equal_production_{group}"] = equal / len(INDEX[group])
                assert fields[f"equal_production_{group}"] == fields[f"mean_raw_{group}"]
            detail.append(fields)
        if target == "baseline":
            continue
        for name, reference in references.items():
            delta = {g: [mean_rate(t, target, g)-mean_rate(reference, target, g)
                         for t in traces] for g in GROUPS}
            global_best = profiles[solved[target, "global"][0]]
            gap = [mean_rate(t, target, "WORLD") - mean_rate(global_best, target, "WORLD")
                   for t in traces]
            assert min(gap) >= 0
            row = dict(goal=target, regime=inst, reference=name, grid_denominator=step,
                       n_orders=len(keys), n_fills=n_fills, gap_min=min(gap), gap_max=max(gap))
            for g in GROUPS:
                row[g+"_delta_min"] = min(delta[g])
                row[g+"_delta_max"] = max(delta[g])
            for g in ("A", "B", "AB"):
                row[g+"_verdict"] = "|".join(sorted({class_label(a, z)
                                                  for a, z in zip(delta[g], delta["WORLD"])}))
            summary.append(row)
    return {"theory_orders": detail, "theory_comparisons": summary, "theory_ranges": regions}


def check_mixed(profiles):
    """A nondegenerate product mixture, exact best replies against distributions."""
    mix_a = [((F(3, 5), F(1, 5)), F(1, 2)), ((F(4, 5), F(1, 5)), F(1, 2))]
    mix_b = [((F(2, 5), F(3, 5)), F(1, 2)), ((F(1, 2), F(1, 2)), F(1, 2))]
    for target in ("raw", "production"):
        for j, (me, other) in enumerate([(mix_a, mix_b), (mix_b, mix_a)]):
            values = {}
            for action in {p[j] for p in profiles}:
                values[action] = sum(prob*profiles[(action, opp) if not j else
                                                   (opp, action)][target][j]
                                     for opp, prob in other)
            assert sum(prob * values[action] for action, prob in me) == min(values.values())


def boundaries():
    """Controlled mechanisms, each line identifies a specific feasible policy."""
    def orders(xa, ya, xb, yb):
        return ((F(xa, 20), F(ya, 20)), (F(xb, 20), F(yb, 20)))
    at_low = orders(12, 4, 8, 12)
    at_high = orders(10, 4, 10, 10)
    terminal_ne = orders(10, 4, 10, 0)
    pure = replace(BASE, resale=(F(0),)*3)
    equal = replace(pure, theta=(F(1, 5),)*5, feedback=F(0))
    little = replace(BASE, feedback=F(1, 5))
    selective = replace(BASE, resale=(F(0), F(0), F(1, 2)))
    tests = [
        ("base_NE_lower_t", BASE, at_low), ("base_NE_upper_t", BASE, at_high),
        ("base_terminal_NE", BASE, terminal_ne),
        ("no_compensation", pure, at_low),
        ("uniform_no_compensation_no_feedback", equal, at_low),
        ("weak_feedback", little, at_low),
        ("raw_reversal_share", selective, orders(19, 1, 8, 12)),
        ("raw_reversal_NE", selective, at_high),
        ("ample_common_capacity", replace(BASE, capacity=F(2)), SHARE),
        ("no_common", replace(BASE, capacity=F(0)), orders(0, 4, 0, 12)),
        ("no_private_backup", replace(BASE, alt=ZERO), orders(10, 0, 10, 0)),
    ]
    rows = []
    for name, model, p in tests:
        t = settle(p, model)
        if name == "uniform_no_compensation_no_feedback":
            for k in TARGETS:
                assert total(t[k], "WORLD") == total(settle(NO_BUY, model)[k], "WORLD")
        if name == "weak_feedback":
            assert t["terminal"][1] < settle(terminal_ne, model)["terminal"][1]
        if name in ("base_NE_lower_t", "base_NE_upper_t"):
            assert total(t["production"], "AB") < total(settle(SHARE)["production"], "AB")
            assert total(t["production"], "WORLD") > total(settle(NO_BUY)["production"], "WORLD")
        if name == "raw_reversal_NE":
            h = settle(orders(19, 1, 8, 12), model)
            assert total(t["raw"], "AB") < total(h["raw"], "AB")
            assert total(t["raw"], "WORLD") > total(h["raw"], "WORLD")
        if name == "ample_common_capacity":
            assert total(t["raw"], "AB") == 0
        row = dict(case=name, K=model.capacity, bA=model.alt[0], bB=model.alt[1],
                   mu=model.feedback, **trace_fields(t))
        for c, r in zip("CDE", model.resale):
            row["rho_"+c] = r
        for c, coefficient in zip("ABCDE", model.theta):
            row["theta_"+c] = coefficient
        for endpoint, group in product(TARGETS, GROUPS):
            row[f"{endpoint}_{group}"] = total(t[endpoint], group)
        rows.append(row)
    retry = retry_private(SHARE)
    assert retry["y"] == (F(1, 5), F(1, 2))
    assert total(retry["raw"], "AB") == F(3, 10)
    assert retry_private(at_high)["raw"] == settle(at_high)["raw"]
    return rows


def sensitivity():
    """Exact finite-action checks of the comparative statics, with ties."""
    rows = []
    variants = ([("mu", v, replace(BASE, feedback=v))
                 for v in [F(0), F(1, 5), F(4, 9), F(2, 3)]]
                + [("K", v, replace(BASE, capacity=v))
                   for v in [F(0), F(4, 5), F(1), F(6, 5), F(2)]]
                + [("rho_C", v, replace(BASE, resale=(v, F(1, 2), F(1, 10))))
                   for v in [F(1, 4), F(2, 5), F(1, 2), F(1)]])
    for param, value, m in variants:
        profiles, solved, _ = exact_game(m, 10)
        if param == "mu":
            if value == 0:
                assert solved["raw", "NE"] == solved["terminal", "NE"]
            for p in solved["terminal", "NE"]:
                z = profiles[p]
                if value > 0:
                    assert z["q"] == (F(1, 2),) * 2
                    if value != F(4, 9):
                        assert z["y"][1] == (F(1, 2) if value < F(4, 9) else F(0))
        if param == "K" and F(4, 5) <= value < F(6, 5):
            for p in solved["raw", "NE"]:
                z = profiles[p]
                assert F(2, 5) <= z["q"][1] <= value / 2
                assert z["raw"][:2] == (F(4, 5)-value+z["q"][1], 0)
        if param == "rho_C":
            for p in solved["production", "NE"]:
                z = profiles[p]
                expected = F(39, 50) - F(2, 5)*value - z["q"][1]/20
                assert total(z["production"], "WORLD") == expected
        for k in TARGETS:
            ne = [profiles[p] for p in solved[k, "NE"]]
            row = dict(parameter=param, value=value, grid_denominator=10, target=k,
                       n_NE=len(ne), n_fills=len({(z["q"], z["y"]) for z in ne}))
            for label, f in [
                ("q_B", lambda z: z["q"][1]), ("y_B", lambda z: z["y"][1]),
                ("AB_t", lambda z: total(z[k], "AB")),
                ("world_t", lambda z: total(z[k], "WORLD"))
            ]:
                vals = list(map(f, ne))
                row[label+"_min"], row[label+"_max"] = min(vals), max(vals)
            for regime, group in [("joint", "AB"), ("global", "WORLD")]:
                row[regime+"_best_t"] = total(profiles[solved[k, regime][0]][k], group)
            rows.append(row)
    return rows


def pulse_ledger(horizon=10):
    """New-stock balance and timing by country. All loss signs are positive."""
    rows = []
    for name, p in [("none", NO_BUY), ("share", SHARE),
                    ("NE_low", ((F(3, 5), F(1, 5)), (F(2, 5), F(3, 5)))),
                    ("NE_high", ((F(1, 2), F(1, 5)), (F(1, 2), F(1, 2))))]:
        trace = settle(p)
        for t in range(1, horizon+1):
            for j, country in enumerate("ABCDE"):
                raw = trace["raw"][j] if t == 1 else F(0)
                heads = 10*trace["production"][j] if t == 2 else F(0)
                meat = trace["production"][j] if t == 3 else F(0)
                exports = trace["late"] if t == 3 and j == 4 else F(0)
                imports = trace["late"] if t == 4 and j == 1 else F(0)
                rows.append(dict(policy=name, round=t, area=country, raw_gap_t=raw,
                                 first_stage_gap_units=heads, final_stage_gap_t=meat,
                                 reserved_export_gap_t=exports, inbound_gap_t=imports,
                                 terminal_gap_t=meat-exports+imports,
                                 new_source_stock_t="", source_stock_close_t=""))
            rows.append(dict(policy=name, round=t, area="S", raw_gap_t=0,
                             first_stage_gap_units=0, final_stage_gap_t=0,
                             reserved_export_gap_t=0, inbound_gap_t=0, terminal_gap_t=0,
                             new_source_stock_t=trace["held"] if t == 1 else 0,
                             source_stock_close_t=trace["held"]))
        for k, col in [("raw", "raw_gap_t"), ("production", "final_stage_gap_t"),
                       ("terminal", "terminal_gap_t")]:
            for j, country in enumerate("ABCDE"):
                assert sum(r[col] for r in rows if r["policy"] == name
                           and r["area"] == country) == trace[k][j]
    return rows


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        for row in rows:
            out.writerow({k: f"{float(v):.12g}" if isinstance(v, F) else v
                          for k, v in row.items()})


def run(write=True):
    if not __debug__:
        raise RuntimeError("Run without Python -O to enable exact tests.")
    checks = []
    for step in (10, 20):
        profiles, solved, br = exact_game(BASE, step)
        for (target, regime), keys in solved.items():
            empirical = set(keys)
            analytic = {p for p, t in profiles.items() if in_solution(t, target, regime)}
            assert empirical == analytic, (step, target, regime)
            if regime == "NE":
                assert all(continuous_deviations(profiles[k], target) == ZERO for k in keys)
            checks.append(dict(grid_denominator=step, profiles=len(profiles), goal=target,
                               regime=regime, optimal_orders=len(keys),
                               distinct_fills=len({(profiles[k]["q"], profiles[k]["y"])
                                                   for k in keys}), analytic_match=True))
        check_mixed(profiles)
        print(f"Grid 1/{step}: {len(profiles)} action pairs. All 9 sets verified.")
        if step == 10:
            tables = report(profiles, solved, br, step)
    tables["theory_checks"] = checks
    tables["theory_boundaries"] = boundaries()
    tables["theory_sensitivity"] = sensitivity()
    tables["theory_ledger"] = pulse_ledger()
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
        for name, rows in tables.items():
            write_csv(OUT / f"{name}.csv", rows)
    print("Passed: exact continuous BR, mixed witness, independent ledgers and boundaries.")
    print({name: len(rows) for name, rows in tables.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="test without writing files")
    args = parser.parse_args()
    run(not args.check_only)

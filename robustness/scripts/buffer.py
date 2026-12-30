"""Single-route cuts with spare capacity at other foreign suppliers.

Each intervention is evaluated in isolation. Reserve deliveries replace the
same mix of uses at the same destination, with no diversion from other buyers.
The cap is a scenario assumption. FABIO does not measure spare capacity.
"""

import numpy as np
import pandas as pd


CUTS = (0.10, 0.20, 0.50, 1.00)
RESERVES = (0.00, 0.05, 0.10, 0.20)
COLUMNS = (
    "year", "product", "lambda", "delta", "n", "k", "n_unbuffered", "n_affected",
    "sum_loss_t", "top_loss_t", "top_loss_share", "remaining_F",
    "capture_T", "capture_P", "capture_q", "capture_volume", "capture_cut",
    "overlap_cut", "turnover_cut",
)


def _selection(score, k):
    """Membership probabilities for a uniform draw among cutoff ties."""
    cutoff = np.partition(score, len(score) - k)[-k]
    tied = np.isclose(score, cutoff, rtol=1e-12, atol=0)
    high = (score > cutoff) & ~tied
    weights = high.astype(float)
    weights[tied] = (k - high.sum()) / tied.sum()
    return weights


def _residual(cut, capacity):
    # Avoid creating positive shortages at a floating-point break-even point.
    diff = cut - capacity
    return np.where(diff > cut * 1e-12, diff, 0.0)


def summarize(edges, year, food_total):
    """Return one row per year, product, reserve rate (lambda), and cut (delta).

    Input is the full foreign route table. q is baseline raw tonnes. T, P, F
    are food tonnes lost for a complete cut under direct, domestic propagation
    and unrestricted propagation, respectively. food_total is global baseline
    food tonnage. The pooled reserve includes ROW and small routes, but ranking
    candidates exclude ROW and require q >= 10,000. Include product pools with
    at least 10 candidates and positive aggregate F before any buffering.

    n is the fixed count eligible, k = ceil(n/10). n_unbuffered counts routes
    with a remaining raw shortage and n_affected those with positive food loss.
    sum_loss_t and top_loss_t sum F losses over all individual interventions
    and over the k worst, respectively. top_loss_share divides top_loss_t by
    food_total. These are sums of separate shocks, not a joint simulation.
    remaining_F is sum_loss_t relative to no reserve at the same severity.

    capture_T, capture_P, capture_q and capture_volume divide current F loss
    captured by k choices by top_loss_t. Rankings use current T, current P,
    residual raw tonnes and baseline raw tonnes, respectively. capture_cut
    instead ranks by F under a complete cut with the same reserve. overlap_cut
    is the sum of min(current, complete) fractional top-k membership weights
    divided by k. turnover_cut = 1 - overlap_cut. All cutoff ties are split
    uniformly. Selection metrics are undefined if the current F loss is zero.
    """
    if not np.isfinite(food_total) or food_total <= 0:
        raise ValueError("food_total must be finite and positive")
    keys = ["origin", "destination", "product"]
    if edges[keys].isna().any().any():
        raise ValueError("Missing route identifiers")
    routes = edges[keys + ["q", "T", "P", "F"]].copy()
    for field in ("origin", "destination"):
        routes[field] = routes[field].str.strip().str.upper()
    if routes.duplicated(keys).any() or (routes.origin == routes.destination).any():
        raise ValueError("Expected one row per foreign origin-destination-product")
    values = routes[["q", "T", "P", "F"]].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (routes.q <= 0).any():
        raise ValueError("Expected finite positive q and nonnegative T, P, F")

    imports = routes.groupby(["destination", "product"], observed=True)["q"].transform("sum")
    routes["others"] = (imports - routes.q).clip(lower=0) / routes.q
    eligible = (routes.origin != "ROW") & (routes.destination != "ROW") & (routes.q >= 10_000)
    output = []
    for product, group in routes.loc[eligible].groupby("product", observed=True):
        n = len(group)
        if n < 10 or group.F.sum() <= 0:
            continue
        k = (n + 9) // 10
        q, direct, domestic, full, others = group[["q", "T", "P", "F", "others"]].to_numpy(
            dtype=float
        ).T
        volume_weights = _selection(q, k)
        for reserve in RESERVES:
            capacity = reserve * others
            complete = _selection(full * _residual(1.0, capacity), k)
            for cut in CUTS:
                fraction = _residual(cut, capacity)
                loss = full * fraction
                selected = _selection(loss, k)
                top = selected @ loss
                total = loss.sum()
                row = {
                    "year": year, "product": product, "lambda": reserve, "delta": cut,
                    "n": n, "k": k, "n_unbuffered": np.count_nonzero(fraction),
                    "n_affected": np.count_nonzero(loss), "sum_loss_t": total,
                    "top_loss_t": top, "top_loss_share": top / food_total,
                    "remaining_F": total / (cut * full.sum()),
                }
                if top > 0:
                    weights = {
                        "T": _selection(direct * fraction, k),
                        "P": _selection(domestic * fraction, k),
                        "q": _selection(q * fraction, k),
                        "volume": volume_weights,
                        "cut": complete,
                    }
                    for name, choice in weights.items():
                        row["capture_" + name] = min(1.0, (choice @ loss) / top)
                    overlap = min(1.0, np.minimum(selected, complete).sum() / k)
                    row["overlap_cut"] = overlap
                    row["turnover_cut"] = 1.0 - overlap
                output.append(row)
    return pd.DataFrame(output, columns=COLUMNS)

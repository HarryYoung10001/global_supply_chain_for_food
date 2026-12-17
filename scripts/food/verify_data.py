"""Independently check the 2013 atlas directly from the original Matrix Market files."""
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.io import mmread

INPUT = Path(__file__).resolve().parents[2] / "data/fabio_2013/input"
HEAD_COUNTS = [3, 11, 13, 14, 16, 35, 46, 57, 77, 82, 85, 91, 99]


def matrix(key):
    result = mmread(INPUT / f"sparse_{key}.mtx").tocsr()
    result.eliminate_zeros()
    return result


def vector(key):
    return matrix(key).toarray().ravel()


def check():
    t = matrix("trade").tocoo()
    x = vector("x0")
    assert t.shape == (24000, 24000) and t.nnz == 650545
    key = (t.col // 125) * 192 + t.row // 125
    item = t.col % 125
    assert np.array_equal(item, t.row % 125)
    assert np.all(t.col // 125 != t.row // 125)
    volume = (x * vector("eta_exp"))[t.col] * t.data
    assert np.all(volume > 0) and np.all(x[t.row] > 0)
    direct = volume / x[t.row]

    ranked = np.lexsort((item, -direct, key))
    representative = ranked[np.r_[True, np.diff(key[ranked]) > 0]]
    pair = key[representative]
    buyer, seller = pair % 192, pair // 192
    assert len(pair) == 32863 and len(np.unique(buyer)) == 185
    mass = np.where(np.isin(item, HEAD_COUNTS), 0, volume)
    totals = np.bincount(key, weights=mass)[pair]
    maximum = np.zeros(192 * 192)
    np.maximum.at(maximum, key, mass)

    def top_sources(score):
        order = np.lexsort((seller, -totals, -score, buyer))
        return order[np.r_[True, np.diff(buyer[order]) > 0]]

    by_mass = top_sources(maximum[pair])
    by_share = top_sources(np.round(direct[representative], 12))
    kept = np.union1d(by_mass, by_share)
    assert len(kept) == 336 and len(np.intersect1d(by_mass, by_share)) == 34
    assert set(seller[kept][buyer[kept] == 37]) == {22, 133}
    assert np.sum(buyer == 37) == 183
    # Compare this digest with the actual commodity opened for every visible arrow in qa.cjs.
    codes = sorted(pair[kept] * 125 + item[representative[kept]])
    digest = sha256(",".join(map(str, codes)).encode("ascii")).hexdigest()
    assert digest == "4d3d00fda2f263905fb05e64365516a7ed4a518624c266117a3303a3f88e5bf5"
    print("336 ordered trade pairs and representative products:", digest)

    def suppliers(country, good):
        pos = np.flatnonzero(t.row == country * 125 + good)
        return pos[np.argsort(-volume[pos])]

    soy = suppliers(37, 106)
    assert len(soy) == 73 and t.col[soy[0]] // 125 == 22
    assert np.sum(key == 22 * 192 + 37) == 72 and np.sum(key == 37 * 192 + 22) == 67
    assert round(volume[soy[0]], 2) == 30922532.64
    assert round(direct[soy[0]] * 100, 2) == 41.17
    assert round(volume[soy[:3]].sum() / volume[soy].sum() * 100, 2) == 94.29
    assert round(direct[soy[:3]].sum() * 100, 2) == 79.29
    wheat = suppliers(85, 121)
    assert len(wheat) == 115 and round(volume[wheat[:8]].sum() / volume[wheat].sum() * 100, 2) == 82.12
    inputs = matrix("nu").multiply(x * vector("eta_prod")).tocsr()
    outputs = matrix("alpha").tocsc()
    assert (inputs.nnz, outputs.nnz, matrix("beta").nnz) == (37067, 9444, 3997)
    press, planting, pigs = (37 * 118 + k for k in (100, 101, 71))
    assert inputs[press, 4731] > 0 and set(outputs[:, press].nonzero()[0]) == {4729, 4730}
    assert inputs[planting, 4731] > 0 and outputs[4731, planting] > 0
    feed = np.sort(inputs[pigs].data)[::-1]
    assert len(feed) == 39 and round(feed[:8].sum() / feed.sum() * 100, 2) == 82.72
    print("Trade coverage, co-products, planting cycle and feed inputs passed.")


if __name__ == "__main__":
    check()

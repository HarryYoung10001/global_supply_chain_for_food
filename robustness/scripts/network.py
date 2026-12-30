"""FABIO v2 proportional exposure model. Baseline quantities never leave the local study."""
from pathlib import Path
import hashlib
import json
import warnings

import numpy as np
import pandas as pd
import rdata
from scipy.sparse import csc_matrix, coo_matrix, diags, eye
from scipy.sparse.linalg import splu

PROJECT = Path(__file__).resolve().parents[1]
RAW = PROJECT.parent / "data" / "fabio_v2_beta" / "raw"
OUT = PROJECT / "results"
YEARS = list(range(2010, 2024))
N, C, P = 181, 123, 119
PRODUCT = np.arange(N * C) % C
COUNTRY = np.arange(N * C) // C
PRIMARY = PRODUCT < 62
U_COUNTRY = np.arange(N * P) // P
MODELS = ("D", "T", "P", "A", "Pplus", "H1", "H2", "B1", "B2", "F")


def load_tables():
    manifest = json.loads((RAW.parent / "manifest.json").read_text(encoding="utf-8-sig"))
    for rec in manifest["files"]:
        fn = RAW.parent / rec["path"]
        if fn.suffix == ".csv" or fn.stem in {"mr_use", "mr_sup_mass", "Y"}:
            with fn.open("rb") as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == rec["sha256"]
    tables = []
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Missing constructor.*")
        for fname in ("mr_use", "mr_sup_mass", "Y"):
            table = rdata.read_rds(RAW / (fname + ".rds"))
            assert list(table) == [str(y) for y in YEARS]
            tables.append(table)
    return tables


def sparse(obj, shape):
    assert tuple(obj.Dim) == shape
    a = csc_matrix((obj.x, obj.i, obj.p), shape=shape, copy=True)
    a.check_format(full_check=True)
    a.eliminate_zeros()
    assert np.isfinite(a.data).all()
    return a


def colnorm(a):
    total = a.sum(0).A1
    return (a @ diags(1 / np.where(total > 0, total, 1))).tocsr()


def within(a):
    k = a.tocoo()
    keep = COUNTRY[k.row] == COUNTRY[k.col]
    return coo_matrix((k.data[keep], (k.row[keep], k.col[keep])), shape=k.shape).tocsr()


def reachable(k):
    """Only products reachable *from* a primary supply shock can have a nonzero loss."""
    live = PRIMARY.copy()
    while True:
        new = ((k.T @ live.astype(float)) > 0) | live
        if np.array_equal(live, new):
            return live
        live = new


def solver(k, live):
    # Prune closed, unreachable classes. Every retained class can reach a
    # primary sink in the backward direction. Never invert the full matrix.
    a = k[live][:, live]
    lu = splu((eye(a.shape[0]) - a).tocsc())

    def solve(f):
        z = np.zeros_like(f)
        z[live] = lu.solve(f[live])
        np.testing.assert_allclose(z[live], (f + k @ z)[live], rtol=1e-10, atol=1e-5)
        assert z.min() > -1e-5
        return z.clip(min=0)
    return solve


class Year:
    def __init__(self, year, tables):
        self.year = year
        use, supply, demand = [d[str(year)] for d in tables]
        items = pd.read_csv(RAW / "items.csv")
        io = pd.read_csv(RAW / "io_labels.csv")
        su = pd.read_csv(RAW / "su_labels.csv")
        fd = pd.read_csv(RAW / "fd_labels.csv")
        self.iso = pd.read_csv(RAW / "regions.csv").iso3c.to_numpy()
        self.codes = items.comm_code.to_numpy()
        self.groups = items.comm_group.to_numpy()
        np.testing.assert_array_equal(self.codes, [f"c{i:03d}" for i in range(1, C+1)])
        assert (items.group == "Primary crops").to_list() == [True]*62 + [False]*(C-62)
        np.testing.assert_array_equal(io.iso3c, self.iso[COUNTRY])
        np.testing.assert_array_equal(io.comm_code, self.codes[PRODUCT])
        np.testing.assert_array_equal(su.iso3c, self.iso[U_COUNTRY])
        np.testing.assert_array_equal(su.proc_code, np.tile(su.proc_code.iloc[:P], N))
        np.testing.assert_array_equal(demand.Dimnames[0], io.iso3c + "_" + io.comm_code)
        np.testing.assert_array_equal(demand.Dimnames[1], fd.iso3c + "_" + fd.fd)
        np.testing.assert_array_equal(fd.iso3c[fd.fd == "food"], self.iso)
        proc_id = su.proc_code.str[1:].astype(int).to_numpy()
        self.active = (proc_id > 62) & (proc_id != 120)
        self.U = sparse(use, (N*C, N*P))
        self.S = sparse(supply, (N*P, N*C))
        self.Y = sparse(demand, (N*C, 4*N))[:, fd.fd.to_numpy() == "food"].tocsr()
        assert min(self.U.min(), self.S.min(), self.Y.min()) >= 0
        a, b = self.S.nonzero()
        assert (U_COUNTRY[a] == COUNTRY[b]).all()
        assert (self.active[a] == (~PRIMARY[b] & (PRODUCT[b] != 122))).all()
        units = pd.factorize(io.unit)[0]
        assert units.max() < 10
        for m in (self.U, self.S.T):
            i, j = m.nonzero()
            assert np.unique(10*j+units[i]).size == np.unique(j).size
        assert (io.unit.to_numpy()[self.Y.nonzero()[0]] == "tonnes").all()
        self.Sbar = colnorm(self.S)
        self.f = self.Y.sum(1).A1
        self.dom = self.Y[np.arange(N*C), COUNTRY].A1
        self.total = self.f.sum()
        self.q = self.U.sum(1).A1 + self.f
        # Alternative metric: each globally consumed product or each market
        # has equal weight. Scale back to the same total for easier comparisons.
        prod = np.bincount(PRODUCT, self.f)
        w_p = (self.total / (prod > 0).sum()) / np.where(prod > 0, prod, np.inf)
        market = self.Y.sum(0).A1
        w_m = (self.total / (market > 0).sum()) / np.where(market > 0, market, np.inf)
        self.food = np.column_stack((self.f, self.f*w_p[PRODUCT], self.Y @ w_m))
        self.local = np.column_stack((self.dom, self.dom*w_p[PRODUCT], self.dom*w_m[COUNTRY]))
        np.testing.assert_allclose(self.food.sum(0), self.total, rtol=1e-10)
        self.info = dict(year=year, food_t=self.total, food_goods=int((prod > 0).sum()),
                         U_links=self.U.nnz, S_links=self.S.nnz, food_links=self.Y.nnz,
                         no_output_food=self.f[self.S.sum(0).A1 == 0].sum()/self.total)

    def coefficients(self, recipe):
        u = self.U
        if recipe == "equal_input":
            # Give each input type equal weight within a process. Preserve the
            # actual supplier mix within an input type. No cross-unit sums.
            a = u.tocoo()
            key = a.col*C + PRODUCT[a.row]
            masses = np.bincount(key, weights=a.data)
            u = coo_matrix((a.data/masses[key], (a.row, a.col)), shape=u.shape)
        u = colnorm(u) @ diags(self.active.astype(float))
        if recipe == "attenuated":
            u = 0.8 * u
        k = (u @ self.Sbar).tocsr()
        assert k[:, PRIMARY].nnz == 0
        assert k.sum(0).max() < 1 + 1e-10
        return u, k

    def simulate(self, recipe="volume"):
        """Adjoint solution. All returned losses correspond to delta=1 before buffering."""
        u, k = self.coefficients(recipe)
        live = reachable(k)
        d = within(k)
        x = k - d
        solve = solver(k, live)
        local_solve = solver(d, live)
        f = self.food if recipe == "volume" else self.food[:, :1]
        home = self.local[:, :f.shape[1]]
        z = solve(f)
        z0 = local_solve(home)
        z1 = local_solve((f - home).clip(min=0) + x @ z0)
        z2 = local_solve(x @ z1)
        plus = local_solve(f)
        kh = k @ f
        scores = dict(D=home, T=f, P=z0, A=z0+f-home, Pplus=plus, H1=f+kh,
                      H2=f+kh+k@kh, B1=z0+z1, B2=z0+z1+z2, F=z)
        # Total primary mass still missing after one border can never exceed
        # the mass that would reach a second crossing.
        assert np.all((z - z0 - z1)[PRIMARY].sum(0) <= (x @ z1).sum(0)+1e-4)
        if recipe == "volume":
            self.info.update(reachable=int(live.sum()), transitions=k.nnz,
                             border_bound=(x @ z1)[:, 0].sum()/self.total)
        frames = []
        for j, metric in enumerate(["tonnes", "equal_food", "equal_market"][:f.shape[1]]):
            m = {key: v[PRIMARY, j].clip(min=0) for key, v in scores.items()}
            for lo, hi in [("D","T"),("D","P"),("P","A"),("T","A"),("A","Pplus"),
                           ("Pplus","B1"),("B1","B2"),("B2","F"),("H1","H2"),("H2","F")]:
                assert (m[lo] - m[hi]).max() < 1e-4, (lo, hi)
            assert m["F"].sum() <= self.total + 1e-4
            frames.append(pd.DataFrame(dict(year=self.year, spec=metric if recipe=="volume" else recipe,
                     origin=self.iso[COUNTRY[PRIMARY]], product=self.codes[PRODUCT[PRIMARY]],
                     group=self.groups[PRODUCT[PRIMARY]], q=self.q[PRIMARY], **m)))
        edges = None
        if recipe == "volume":
            edges = self.edge_scores(u, z0[:, 0], z[:, 0])
        return pd.concat(frames, ignore_index=True), edges

    def edge_scores(self, u, z0, z):
        """Partition each primary origin's score by place of FIRST delivery."""
        n = int(PRIMARY.sum())
        fd = self.Y[PRIMARY].toarray()
        def collapse(mat):
            a = mat[PRIMARY].tocoo()
            return np.bincount(a.row*N + U_COUNTRY[a.col], weights=a.data, minlength=n*N).reshape(n, N)
        raw = fd + collapse(self.U)
        def indirect(w):
            return collapse(u @ diags(self.Sbar @ w))
        full = fd + indirect(z)
        home = fd + indirect(z0)
        np.testing.assert_allclose(full.sum(1), z[PRIMARY], rtol=1e-9, atol=1e-5)
        np.testing.assert_allclose(raw.sum(1), self.q[PRIMARY], rtol=1e-9, atol=1e-5)
        ii, jj = np.where((raw > 0) & (COUNTRY[PRIMARY,None] != np.arange(N)))
        self.info.update(foreign_edges=len(ii), foreign_q=raw[ii,jj].sum(),
                         foreign_loss=full[ii,jj].sum())
        return pd.DataFrame(dict(origin=self.iso[COUNTRY[PRIMARY][ii]], destination=self.iso[jj],
                    product=self.codes[PRODUCT[PRIMARY][ii]], q=raw[ii,jj], T=fd[ii,jj],
                    P=home[ii,jj], F=full[ii,jj]))

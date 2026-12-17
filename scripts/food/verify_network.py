"""核对全图 ZIP 中每一条关系，并验证三种干预与同轮基准。"""

import csv
import io
from zipfile import ZipFile

import numpy as np

from network_model import ARCHIVE, INPUT, Network, relative_loss


def check_archive(net):
    with ZipFile(ARCHIVE) as archive:
        assert archive.read("license.txt") == (INPUT.parent / "license.txt").read_bytes()
        assert "CC BY 4.0" in archive.read("README.md").decode("utf-8")
        with archive.open("nodes.csv") as data:
            nodes = list(csv.DictReader(io.TextIOWrapper(data, encoding="utf-8-sig")))
        assert len(nodes) == 46656
        ids = [row["Id"] for row in nodes]
        assert ids == [f"I{i+1}" for i in range(24000)] + [f"P{p+1}" for p in range(22656)]
        active = {r["Id"] for r in nodes if r["active"] == "1"}
        assert len(active) == 27609 and sum(i.startswith("I") for i in active) == 17200
        assert len({r["code"] for r in nodes if r["Id"] in active}) == 186
        assert nodes[24000+4466]["name"] == "Soyabean Oil extraction"
        assert nodes[4730]["code"] == "CHN" and nodes[4702]["unit"] == "head"
        units = [r["unit"] for r in nodes[:24000]]
        for field, values in (("x0", net.x0), ("startstock", net.stock),
                              ("eta_exp", net.exp), ("eta_prod", net.prod)):
            np.testing.assert_array_equal([float(r[field]) for r in nodes[:24000]], values)
        isolates = [r["Id"] for r in nodes[:24000] if r["Id"] not in active
                    and (float(r["x0"]) or float(r["startstock"]))]
        assert len(isolates) == 9 and "I18752" in isolates

        # 独立以按列缩放的稀疏矩阵计算首轮物量，再按源、目标及单位逐条核验。
        trade = net.trade.multiply(net.exp * net.x0).tocsr()
        inputs = net.nu.multiply(net.prod * net.x0).tocsr()
        outputs = net.alpha.multiply(inputs.sum(axis=1).A.ravel()).tocsr()
        checks = [
            ("T", net.trade, trade, 650545, 0, 0),
            ("nu", net.nu, inputs, 37067, 0, 24000),
            ("alpha", net.alpha, outputs, 9444, 24000, 0),
            ("beta", net.beta, net.beta, 3997, 24000, 0),
        ]
        seen = set()
        with archive.open("edges.csv") as data:
            rows = csv.reader(io.TextIOWrapper(data, encoding="utf-8-sig"))
            assert next(rows) == ["Source", "Target", "Type", "relation", "parameter",
                                  "parameter_unit", "first_flow", "flow_unit"]
            for key, matrix, flow, count, source_offset, dest_offset in checks:
                coo = matrix.tocoo()
                assert coo.nnz == flow.nnz == count
                totals = np.empty(count)
                for j, (u, v) in enumerate(zip(coo.col.tolist(), coo.row.tolist())):
                    src, dst, kind, rel, param, param_unit, amount, unit = next(rows)
                    assert src == ids[source_offset+u] and dst == ids[dest_offset+v]
                    assert kind == "Directed" and rel == key and float(param) == coo.data[j]
                    assert unit == units[u if key == "nu" else v]
                    if key == "alpha":
                        assert param_unit == unit + "/" + units[inputs.indices[inputs.indptr[u]]]
                    else:
                        assert param_unit == (unit if key == "beta" else "share")
                    totals[j] = float(amount)
                    seen.update((src, dst))
                np.testing.assert_allclose(totals, flow.data, rtol=1e-14, atol=0)
                assert np.all(totals > 0)
            assert next(rows, None) is None and seen == active
        first = trade.sum(axis=1) + outputs.sum(axis=1) + net.beta.sum(axis=1)
        np.testing.assert_allclose(first.A.ravel() + net.stock, net.simulate()[0], rtol=1e-12)
        print("Checked all 46,656 indexed nodes and 701,053 directed edges.")


def check_scenarios(net):
    base = net.simulate()
    assert base.shape == (10, 24000)
    assert np.isnan(relative_loss(base, base)[1, 18751])
    assert np.sum((net.p_degree == 0) & net.active_p) == 562
    for target, to in (("P4467", None), ("I4731", None), ("I2857", "I4732")):
        np.testing.assert_array_equal(net.simulate(target, 0, to), base)
    no_output = np.flatnonzero((net.p_degree == 0) & net.active_p)[0]
    for args in [(f"P{no_output+1}",), ("I18752",), ("P0",), ("I2857", 1, "I4731"),
                 ("P4467", 1.1), ("I4731", -0.5)]:
        with np.testing.assert_raises(ValueError):
            net.simulate(*args)

    press = net.simulate("P4467", 0.5)
    oil = net.simulate("I4731", 0.5)
    blocked = net.simulate("I2857", 1, to="I4732")
    diverted = net.simulate("I2857", 1, to="I4732", supplier="I22857", redirect=0.1)
    np.testing.assert_array_equal(net.simulate("I2857", 1, to="I4732", supplier="I22857"), blocked)
    np.testing.assert_allclose((diverted[0]-blocked[0]).sum(), 0, atol=1e-6)
    np.testing.assert_allclose(diverted[0, 4731]-blocked[0, 4731], 1465022.23748826)
    np.testing.assert_allclose(relative_loss(base, diverted)[9, [4731, 13856, 10981, 4701]],
                               [0.476737, 0.076785, 0.064904, 0.074903], atol=1e-6, rtol=0)
    gain = net.simulate("I2857", 0, to="I4732", supplier="I22857", redirect=0.1)
    assert relative_loss(base, gain)[0, 4731] < 0
    for supplier in ("I2857", "I22856", "P4467"):
        with np.testing.assert_raises(ValueError):
            net.simulate("I2857", 1, to="I4732", supplier=supplier, redirect=0.1)
    maize = net.simulate("I22302")
    external = net.simulate("P3", 0.5)
    for case in (press, oil, blocked, maize, external):
        assert np.all(np.isfinite(case)) and np.all(case >= 0) and np.all(case <= base + 1e-8)
    # 阿富汗苹果的首轮库存调整非零。只有产品干预直接削减这项调整。
    np.testing.assert_allclose(base[0, 2] - external[0, 2], net.beta[2, 2] * 0.5)
    local = net.simulate("I3", 0.5)
    assert net.stock[2] > 0
    np.testing.assert_allclose(external[0, 2] - local[0, 2], net.stock[2] * 0.5)
    np.testing.assert_allclose(press[:, 4730], oil[:, 4730], rtol=1e-12)
    assert np.all(press[:2, 4701] == base[:2, 4701]) and press[2, 4701] < base[2, 4701]
    cols = [4730, 4729, 4702, 4701, 13979, 10979]
    np.testing.assert_allclose(relative_loss(base, press)[9, cols],
                               [0.4502660432, 0.4998289513, 0.0694038506, 0.0684683019,
                                0.4795052419, 0.0828162819], atol=1e-10, rtol=0)
    np.testing.assert_allclose(relative_loss(base, oil)[9, cols],
                               [0.4502660432, 0, 0, 0, 0, 0], atol=1e-10, rtol=0)
    np.testing.assert_allclose(relative_loss(base, blocked)[[0, 3, 9], 4731],
                               [0.4116561796, 0.4908246235, 0.5001899892], atol=1e-10, rtol=0)
    np.testing.assert_allclose(relative_loss(base, maize)[[0, 3, 9], 16958],
                               [0, 0.1277656837, 0.2493803905], atol=1e-10, rtol=0)
    np.testing.assert_array_equal(net.simulate(), base)
    print("Checked joint output, local product, trade, redirection, zero cuts and baselines.")


def check_paper(net):
    """按补表的地区先加总再计算比率，验证论文笔记中的复算值。"""
    with (INPUT / "country-information.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    base = net.simulate()

    def regional(target, region, item, cut=1.0):
        indexes = [int(r["index"])*125 + item for r in rows if r["region"] == region]
        assert len(indexes) == {"Europe South": 12, "Europe North": 10, "Asia South": 8}[region]
        shocked = net.simulate(target, cut)
        return 100 * (1 - shocked[-1, indexes].sum() / base[-1, indexes].sum())

    np.testing.assert_allclose(
        [regional("I22302", "Europe South", 83, cut) for cut in (0.1, 0.5, 1)],
        [6.99301, 15.12720, 15.83187], atol=1e-5)
    np.testing.assert_allclose(regional("I22334", "Europe South", 83), 0.0016, atol=1e-5)
    for target in ("I22365", "P21113"):
        np.testing.assert_allclose(regional(target, "Asia South", 114), 67.65638, atol=1e-5)
    np.testing.assert_allclose(regional("P21113", "Europe North", 113), 39.0758, atol=1e-4)
    np.testing.assert_allclose(regional("I22365", "Europe North", 113), 0, atol=1e-7)
    pork = net.codes.index("DEU") * 125 + 76
    for code, item, result in (("DNK", 77, 11.8), ("DNK", 76, 3.7), ("FRA", 121, 4.4)):
        target = f"I{net.codes.index(code)*125 + item + 1}"
        assert round(100 * relative_loss(base, net.simulate(target))[-1, pork], 1) == result
    grain = net.trade.tocoo()
    volume = grain.data * (net.exp * net.x0)[grain.col]
    assert np.sum((grain.col % 125 == 51) & (volume >= 1)) == 7977
    assert (np.sum(net.p_degree > 1), np.sum(net.i_degree > 1)) == (2283, 978)
    print("Checked paper cases, regional denominators and the one-tonne discrepancy.")


if __name__ == "__main__":
    network = Network()
    check_archive(network)
    check_scenarios(network)
    check_paper(network)

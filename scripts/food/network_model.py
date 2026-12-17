"""FABIO 2013 全图导出及单项持续干预。运行说明见同目录 MODEL.md。"""

import argparse
import csv
import io
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
from scipy.io import mmread


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data/fabio_2013/input"
ARCHIVE = ROOT / "outputs/food_graph.zip"
HEADS = {3, 11, 13, 14, 16, 35, 46, 57, 77, 82, 85, 91, 99}  # 0-based, item-index.csv


def read_index(key):
    with (INPUT / f"{key}-index.csv").open(encoding="utf-8") as file:
        return [row[0] for row in csv.reader(file, delimiter="\t")]


def matrix(key):
    values = mmread(INPUT / f"sparse_{key}.mtx").tocsr()
    values.eliminate_zeros()
    return values


def relative_loss(base, scenario):
    """与同轮基准相比。基准为零时返回 NaN。"""
    ratio = np.full_like(base, np.nan, dtype=float)
    np.divide(scenario, base, out=ratio, where=base > 0)
    return 1.0 - ratio  # 调货后可能超过基准，此时损失率为负。


class Network:
    def __init__(self):
        self.areas, self.items, self.processes = map(read_index, ("country", "item", "process"))
        with (INPUT / "country-information.csv").open(encoding="utf-8") as file:
            codes = {row["area"]: row["code"] for row in csv.DictReader(file)}
        self.codes = [codes[area] for area in self.areas]
        self.trade, self.nu, self.alpha, self.beta = map(matrix, ("trade", "nu", "alpha", "beta"))
        self.x0, self.stock, self.exp, self.prod = (
            matrix(k).toarray().ravel() for k in ("x0", "startstock", "eta_exp", "eta_prod")
        )
        self.n_p, self.n_i = self.nu.shape
        self.units = ["head" if k in HEADS else "tonne" for k in range(len(self.items))]
        self.units *= len(self.areas)
        outputs = self.alpha + self.beta
        self.p_degree = outputs.getnnz(axis=0)
        self.i_degree = outputs.getnnz(axis=1)
        self.active_p = (self.p_degree + self.nu.getnnz(axis=1)) > 0
        self.active_i = (self.i_degree + self.nu.getnnz(axis=0) +
                         self.trade.getnnz(axis=0) + self.trade.getnnz(axis=1)) > 0

    def position(self, node, kind="I"):
        """把一个外部编号转为对应稀疏矩阵的零基位置。"""
        limit = self.n_i if kind == "I" else self.n_p
        if not re.fullmatch(kind + r"[1-9][0-9]*", node) or int(node[1:]) > limit:
            raise ValueError(f"无效编号 {node}，应为 {kind}1 至 {kind}{limit}")
        return int(node[1:]) - 1

    def simulate(self, target=None, cut=1.0, to=None, rounds=10, *, supplier=None, redirect=0.0):
        """返回第 1 至 rounds 轮的产品可用量，列顺序为 I1 至 I24000。"""
        if not 0 <= cut <= 1 or rounds < 1:
            raise ValueError("削减比例应介于 0 和 1，轮数须为正整数")
        if not 0 <= redirect <= 1 or (supplier and not to) or (redirect and not supplier):
            raise ValueError("调货需要指定受阻线路、另一供应商和 0 至 1 的调货比例")
        trade = self.trade
        scales = np.ones(self.n_p)
        product = None
        if to is not None:
            if target is None:
                raise ValueError("贸易干预需要指定起点")
            source, dest = self.position(target), self.position(to)
            if not trade[dest, source]:
                raise ValueError(f"没有 {target} → {to} 这一贸易方向或产品")
            trade = trade.copy()
            trade[dest, source] *= 1 - cut
            if supplier:
                # Only move shares from other existing markets, without adding exports.
                other = self.position(supplier)
                if other == source or not trade[dest, other]:
                    raise ValueError("调货来源必须是向该地供应同种产品的另一出口地")
                column = trade[:, other].tocoo()
                old = column.data.copy()
                keep = column.row == dest
                new = old.copy()
                new[~keep] *= 1 - redirect
                new[keep] += redirect * old[~keep].sum()
                if not np.isclose(new.sum(), old.sum(), rtol=1e-13, atol=1e-15):
                    raise ArithmeticError("调货改变了出口份额总和")
                trade[column.row, other] = new
        elif target is not None and target.startswith("P"):
            p = self.position(target, "P")
            if not self.p_degree[p]:
                raise ValueError(f"{target} 没有产出边")
            scales[p] = 1 - cut
        elif target is not None:
            product = self.position(target)
            if not self.i_degree[product]:
                raise ValueError(f"{target} 没有本地产出")

        external = self.beta @ scales
        x = self.x0
        series = np.empty((rounds, self.n_i))
        for t in range(rounds):
            inputs = self.nu @ (self.prod * x)
            local = self.alpha @ (scales * inputs) + external
            if t == 0:
                local += self.stock
            if product is not None:
                local[product] *= 1 - cut
            x = local + trade @ (self.exp * x)
            series[t] = x
        return series

    def node_rows(self):
        yield ("Id", "Label", "kind", "active", "area", "code", "name", "unit",
               "x0", "startstock", "eta_exp", "eta_prod")
        for i in range(self.n_i):
            a, k = divmod(i, len(self.items))
            code, name = self.codes[a], self.items[k]
            yield (f"I{i+1}", f"{code} · {name}", "product", int(self.active_i[i]),
                   self.areas[a], code, name, self.units[i], self.x0[i], self.stock[i],
                   self.exp[i], self.prod[i])
        for p in range(self.n_p):
            a, k = divmod(p, len(self.processes))
            code, name = self.codes[a], self.processes[k]
            yield (f"P{p+1}", f"{code} · {name}", "process", int(self.active_p[p]),
                   self.areas[a], code, name, "", "", "", "", "")

    def edge_rows(self):
        yield ("Source", "Target", "Type", "relation", "parameter", "parameter_unit",
               "first_flow", "flow_unit")
        exports = self.exp * self.x0
        production = self.prod * self.x0
        inputs = self.nu @ production
        input_units = [None] * self.n_p
        for key, values in (("T", self.trade), ("nu", self.nu),
                            ("alpha", self.alpha), ("beta", self.beta)):
            edges = values.tocoo()
            for u, v, param in zip(edges.col.tolist(), edges.row.tolist(), edges.data.tolist()):
                if key == "T":
                    src, dst = f"I{u+1}", f"I{v+1}"
                    param_unit, flow, unit = "share", param * exports[u], self.units[u]
                elif key == "nu":
                    src, dst = f"I{u+1}", f"P{v+1}"
                    param_unit, flow, unit = "share", param * production[u], self.units[u]
                    if input_units[v] not in (None, unit):
                        raise ValueError(f"工序 {dst} 的投入混有多种单位")
                    input_units[v] = unit
                else:
                    src, dst = f"P{u+1}", f"I{v+1}"
                    unit = self.units[v]
                    if key == "alpha":
                        param_unit, flow = f"{unit}/{input_units[u]}", param * inputs[u]
                    else:
                        param_unit, flow = unit, param
                yield (src, dst, "Directed", key, param, param_unit, flow, unit)

    def export(self, path=ARCHIVE):
        """保留全部索引，按四个非零矩阵导出。固定时间戳使同一环境下的产物可重建。"""
        def entry(name):
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            return info

        with ZipFile(path, "w") as archive:
            for name, rows in (("nodes.csv", self.node_rows()), ("edges.csv", self.edge_rows())):
                with archive.open(entry(name), "w") as stream:
                    with io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as file:
                        csv.writer(file).writerows(rows)
            archive.writestr(entry("README.md"), Path(__file__).with_name("MODEL.md").read_bytes())
            archive.writestr(entry("license.txt"), (INPUT.parent / "license.txt").read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export", help="生成 outputs/food_graph.zip")
    run = commands.add_parser("run", help="模拟一个持续十轮的干预")
    run.add_argument("target", help="工序 P 编号、本地产品 I 编号或贸易起点 I 编号")
    run.add_argument("--to", help="贸易终点 I 编号，仅限贸易干预")
    run.add_argument("--supplier", help="另一出口地的同种产品 I 编号")
    run.add_argument("--redirect", type=float, default=0.0, help="该供应商调出其他市场交付的比例，0 至 1")
    run.add_argument("--cut", type=float, required=True, help="0 至 1 的削减比例")
    run.add_argument("--watch", nargs="+", help="显示这些产品的第 1、4、10 轮结果")
    run.add_argument("--csv", type=Path, help="导出十轮全部产品结果")
    args = parser.parse_args()
    net = Network()
    if args.command == "export":
        net.export()
        print(ARCHIVE)
        return
    if not (args.watch or args.csv):
        parser.error("请提供 --watch 或 --csv")
    try:
        watch = [net.position(node) for node in args.watch or []]
        scenario = net.simulate(args.target, args.cut, args.to, supplier=args.supplier, redirect=args.redirect)
    except ValueError as exc:
        parser.error(str(exc))
    base = net.simulate()
    loss = relative_loss(base, scenario)
    for i in watch:
        a, k = divmod(i, len(net.items))
        print(f"I{i+1} {net.codes[a]} {net.items[k]} ({net.units[i]})")
        for t in (0, 3, 9):
            rate = "NA" if np.isnan(loss[t, i]) else f"{loss[t, i]:.6%}"
            print(f"  t={t+1:2d}  {base[t, i]:,.4f} -> {scenario[t, i]:,.4f}  loss={rate}")
    if args.csv:
        with args.csv.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("target", "to", "cut", "round", "Id", "code", "name", "unit",
                             "baseline", "scenario", "loss_fraction", "supplier", "redirect"))
            for t in range(len(base)):
                for i in range(net.n_i):
                    a, k = divmod(i, len(net.items))
                    writer.writerow((args.target, args.to, args.cut, t+1, f"I{i+1}", net.codes[a],
                                     net.items[k], net.units[i], base[t, i], scenario[t, i],
                                     "" if np.isnan(loss[t, i]) else loss[t, i], args.supplier, args.redirect))


if __name__ == "__main__":
    main()

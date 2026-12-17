from pathlib import Path
import csv, json, base64, gzip
import numpy as np
from scipy.io import mmread

here = Path(__file__).resolve().parent
root = here.parents[1]
data = root / "data/fabio_2013/input"

def read_index(name):
    with (data / (name + "-index.csv")).open(encoding="utf-8") as file:
        return [row[0] for row in csv.reader(file, delimiter="\t")]

def read(name):
    a = mmread(data / f"sparse_{name}.mtx").tocsr()
    a.eliminate_zeros()
    return a

areas, items, processes = map(read_index, ["country", "item", "process"])
with (data / "country-information.csv").open(encoding="utf-8") as file:
    info = {row["area"]:row for row in csv.DictReader(file)}
codes = [info[c]["code"] for c in areas]
regions = [info[c]["region"] for c in areas]
cn = """马尼拉麻 非食用酒精 苹果及制品 驴 香蕉 大麦及制品 菜豆 啤酒 其他酒类 发酵饮料 牛肉 水牛 黄油与酥油 其他骆驼科动物 骆驼 木薯及制品 牛 其他谷物 其他柑橘 丁香 可可豆及制品 椰子油 椰子及椰干 咖啡及制品 椰粕 棉纤维 棉籽 棉籽粕 棉籽油 椰枣 鸡蛋及其他蛋类 动物原脂 鱼与海鲜 饲料作物 其他水果 山羊 葡萄柚及制品 葡萄及制品 牧草 花生粕 花生油 花生仁 其他硬纤维 生皮 蜂蜜 啤酒花 马 黄麻 类黄麻纤维 柠檬与青柠 玉米胚芽油 玉米及制品 肉粉 其他肉类 乳类（不含黄油） 小米及制品 糖蜜 骡 羊肉 坚果 燕麦 可食用内脏 油棕果 其他油料油 其他油料 其他油粕 橄榄油 橄榄 洋葱 橙与柑橘 棕榈油 棕榈仁 棕榈仁粕 棕榈仁油 豌豆 胡椒 猪肉 生猪 辣椒 菠萝 大蕉 马铃薯及制品 家禽 禽肉 其他豆类及制品 兔与野兔 菜籽与芥籽粕 菜籽油与芥籽油 油菜籽与芥籽 大米 米糠油 其他啮齿动物 其他根茎 橡胶 黑麦及制品 籽棉 芝麻 芝麻粕 芝麻油 绵羊 蚕丝 剑麻 其他软纤维 高粱及制品 豆粕 豆油 大豆 其他香料 甜菜 甘蔗 非离心糖 精制糖当量 葵花籽 葵花籽粕 葵花籽油 甘薯 其他甜味剂 茶与马黛茶 烟草 番茄及制品 其他蔬菜 小麦及制品 葡萄酒 原毛 山药""".split()
pcn = """马尼拉麻生产 非食用酒精生产 苹果种植 养驴 驴屠宰 香蕉种植 大麦种植 菜豆种植 养蜂 啤酒酿造 其他酒类生产 饮料发酵 水牛养殖 水牛屠宰 其他骆驼科养殖 其他骆驼科屠宰 骆驼养殖 骆驼屠宰 木薯种植 养牛 牛屠宰 其他谷物种植 其他柑橘种植 丁香种植 可可豆种植 椰子榨油 椰树种植 咖啡种植 棉花种植 棉籽榨油 奶水牛养殖 奶骆驼养殖 奶牛养殖 奶山羊养殖 奶绵羊养殖 椰枣种植 捕捞 饲料种植 其他水果种植 山羊屠宰 山羊养殖 葡萄柚种植 葡萄种植 放牧 花生榨油 花生种植 其他硬纤维生产 啤酒花种植 马养殖 马屠宰 黄麻生产 类黄麻纤维生产 柠檬与青柠种植 玉米胚芽榨油 玉米种植 小米种植 骡养殖 骡屠宰 坚果种植 燕麦种植 油棕果生产 其他油料榨油 其他油料种植 橄榄榨油 橄榄种植 洋葱种植 橙与柑橘种植 棕榈油生产 棕榈仁榨油 豌豆种植 胡椒种植 生猪养殖 生猪屠宰 辣椒种植 菠萝种植 大蕉种植 马铃薯种植 家禽养殖 家禽屠宰 其他豆类种植 兔养殖 兔屠宰 菜籽与芥籽榨油 油菜籽与芥籽种植 稻米生产 米糠榨油 啮齿动物养殖 啮齿动物屠宰 其他根茎种植 橡胶生产 黑麦种植 籽棉生产 芝麻种植 芝麻榨油 绵羊养殖 绵羊屠宰 养蚕 剑麻生产 其他软纤维生产 高粱种植 大豆压榨 大豆种植 其他香料种植 甜菜种植 甘蔗种植 制糖 非离心糖生产 葵花籽种植 葵花籽榨油 甘薯种植 其他甜味剂生产 茶叶种植 烟草种植 番茄种植 其他蔬菜种植 小麦种植 葡萄酒酿造 山药种植""".split()
assert len(cn)==len(items)==125 and len(pcn)==len(processes)==118
# Editorial families for the overview, not an additional production hierarchy.
groups = [
([5,6,15,17,51,55,60,74,81,84,89,92,94,103,115,121,124],[6,7,18,21,54,55,59,69,76,79,84,88,90,99,109,115,117]),
([22,26,41,59,62,64,67,71,88,96,106,112],[26,45,58,60,62,64,83,92,101,107]),
([2,4,18,19,29,34,36,37,49,68,69,75,78,79,80,107,119,120],[2,5,22,23,35,38,41,42,52,65,66,70,73,74,75,102,113,114]),
([7,8,9,20,23,45,56,108,109,110,111,116,117,122],[9,10,11,24,27,47,103,104,105,106,110,111,116]),
([21,24,27,28,39,40,50,63,65,66,70,72,73,86,87,90,97,98,104,105,113,114],[25,29,44,53,61,63,67,68,82,85,93,100,108]),
([0,1,25,42,47,48,93,95,100,101,102,118,123],[0,1,28,46,50,51,89,91,96,97,98,112]),
([3,11,13,14,16,33,35,38,46,57,77,82,85,91,99],[3,12,14,16,19,37,40,43,48,56,71,77,80,86,94]),
([10,31,43,52,53,58,61,76,83],[4,13,15,17,20,39,49,57,72,78,81,87,95]),
([12,30,32,44,54],[8,30,31,32,33,34,36])]
family = {v+125*k:g for g,parts in enumerate(groups) for k,part in enumerate(parts) for v in part}
assert set(family)==set(range(243)),set(range(243))-set(family)
meta = dict(areas=areas, codes=codes, regions=regions, names=cn+pcn, en=items+processes, family=[family[i] for i in range(243)])
# Equal angular spacing for the land outline and FABIO country centroids.
def project(lon, lat):
    return [round((lon + 180) * 3, 2), round((86 - lat) * 3.35 + 28, 2)]

def location(country):
    row = info[country]
    if not row["lat"] or not row["lng"]:
        return None
    return project(float(row["lng"]), float(row["lat"]))

meta["xy"] = [location(country) for country in areas]
land = json.loads((here / "ne_110m_land.geojson").read_text(encoding="utf8"))
paths = []
for feature in land["features"]:
    assert feature["geometry"]["type"] == "Polygon"
    for ring in feature["geometry"]["coordinates"]:
        if max(lat for _, lat in ring) < -60:
            continue
        xy = [project(lon, lat) for lon, lat in ring]
        paths.append("M" + " ".join(f"{x},{y}" for x,y in xy) + "Z")
meta["land"] = "".join(paths)
blocks = [read(name).toarray().astype("<f8").tobytes() for name in ("x0","startstock","eta_exp","eta_prod")]
meta["counts"] = []
for name in ("trade","nu","alpha","beta"):
    a = read(name).tocoo()
    if name == "trade":
        assert np.all(a.row % 125 == a.col % 125)
        assert np.all(a.row // 125 != a.col // 125)
        assert np.all(a.data > 0)
        assert all(meta["xy"][c] or codes[c] == "ROW" for c in set(a.row // 125) | set(a.col // 125))
    meta["counts"].append(a.nnz)
    blocks.extend([a.col.astype("<u2").tobytes(),a.row.astype("<u2").tobytes(),a.data.astype("<f8").tobytes()])
assert meta["counts"] == [650545,37067,9444,3997]
packed = base64.b64encode(gzip.compress(b"".join(blocks),compresslevel=5,mtime=0)).decode()
html = (here/"atlas.html").read_text(encoding="utf8")
def bundle(*files):
    return "\n".join((here / file).read_text(encoding="utf8") for file in files)


for token, value in [
    ("STYLE", bundle("atlas.css", "supply.css", "network.css")),
    ("LOGIC", bundle("trade.js", "supply.js", "network_canvas.js", "network.js", "atlas.js")),
    ("META", json.dumps(meta, ensure_ascii=False)),
    ("DATA", packed),
]:
    html = html.replace("<!--" + token + "-->", value)
output = root/"outputs/food_network.html"
output.write_text(html, encoding="utf8")
print(output,output.stat().st_size)

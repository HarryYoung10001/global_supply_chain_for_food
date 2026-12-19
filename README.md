# 全球粮食供应链图谱

[打开交互图谱](https://harryyoung10001.github.io/global_supply_chain_for_food/) · [进入全网干预](https://harryyoung10001.github.io/global_supply_chain_for_food/#network) · [下载节点与边表](https://github.com/HarryYoung10001/global_supply_chain_for_food/raw/refs/heads/main/outputs/food_graph.zip)

从一条贸易路线追踪粮食如何进入当地生产，再比较供应中断和调整进口来源对各地的影响。图谱使用 FABIO 2013 年模型输入，包含 650,545 条跨地区贸易关系和 50,508 条生产关系。

![全球粮食供应链全景](outputs/food_supply_world.png)

## 进口国保供与全球短缺

[阅读研究结论](outputs/food_strategy/README.md) · [查看六阶段报告](outputs/food_strategy/index.html) · [浏览 742 个模拟情景](outputs/food_strategy/explorer.html) · [复现说明](outputs/food_strategy/复现说明.md)

本版以 2013 年生产贸易网络为基础，比较分散采购、联合采购与全球协调。两个 HTML 文件下载后可在本地浏览器中打开。模拟结果与 2014–2024 年的历史事件检验分开报告。

玉米逐地区账本使用 Git LFS。安装 Git LFS 后，在本分支根目录运行 `git lfs pull`，再用包含 NumPy、pandas、SciPy 和 PyArrow 的 Python 3.12 环境运行 `python -B scripts/food_strategy/run.py --verify`，即可核验结果。完整重算还需要复现说明中列出的本地资料，论文原件、早期实验存档和同学的原始交付文件均未随本版发布。

## 从巴西大豆开始

1. 在「供应链全景」搜索“巴西→中国”，点开大豆，查看中国大陆的进口来源和国内用途。
2. 固定大豆路径，再选择豆油，比较直接进口与国内压榨两种来源。
3. 在「全网干预」选择一条贸易边，对照供应受阻和第三国调货两种情景，查看各轮可用量与无冲击基准的差异。

首轮物量和冲击损失均为模型估计。图谱反映 2013 年的供给关系，无法追踪单批货物的实际去向。

## 使用与复现

- 下载 [离线 HTML](https://github.com/HarryYoung10001/global_supply_chain_for_food/raw/refs/heads/main/outputs/food_network.html)，在现代浏览器中直接打开。页面已内嵌数据和脚本。
- [操作与构建说明](scripts/food/README.md)介绍数据打包、浏览器测试和导出流程。[模型说明](scripts/food/MODEL.md)给出节点定义、计算公式和干预规则。
- 更新 `outputs/food_network.html` 并推送至 `main` 后，GitHub Actions 会将这个单文件发布到 Pages。

## 数据来源

模型与输入来自 [Laber 等，Nature Food (2023)](https://doi.org/10.1038/s43016-023-00771-4) 发布的 [FABIO 2013 数据](https://github.com/L-MoNi/shock-propagation-food-supply/tree/c831901577deda2bc8cad7e5b1c8d12c4f63dcb1/input)，使用 [CC BY 4.0](data/fabio_2013/license.txt) 许可。本项目增加中文索引、稀疏矩阵打包、节点与边表及交互模拟。陆地轮廓来自 [Natural Earth](https://www.naturalearthdata.com/)，属于公共领域。

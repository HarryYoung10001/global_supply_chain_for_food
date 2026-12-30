# 全球粮食供应链网络

## 当前研究 · 评估供应链鲁棒性，需要同时追踪贸易和生产吗？

**[论文写作大纲](paper/写作大纲.md)** · [第六章写作指南](paper/写作大纲.md#6-economic-analysis-of-results) · [阅读论文 PDF](paper/paper.pdf) · [LaTeX 源码](paper/paper.tex) · [分章文件](paper/sections/)

**[研究思路、理论命题、模拟结果与复算步骤](robustness/README.md)** · [网络构建](robustness/scripts/network.py) · [干预实验](robustness/scripts/run.py) · [独立核验](robustness/scripts/verify_forward.py)

对同一批节点和贸易路线施加减供冲击，比较贸易图、生产图与联合网络下的最终食用供应保留率。检验简化网络能否估准损失规模、识别关键节点，以及完全断供的排序能否用于部分减供。各类原料共同进入检验，单一商品仅用于解释机制。

在 FABIO v2 beta 的 14 个年度网络上，722 个商品年度组中有 259 组在合并两张单层图并扣除重复计算后仍漏算超过 5% 的损失。按同一简化模型选出关键的一成节点时，只有 34 组的损失捕获率低于 95%。这是固定份额压力测试的结果。

论文 *How Does Trade–Production Coupling Affect Supply Chain Robustness?* 使用 XeLaTeX 和 BibTeX。在 [paper](paper/) 目录运行 `latexmk -xelatex paper.tex` 即可编译，所需插图已包含在内。

模拟使用经授权的 FABIO v2 beta，核算方法见 [Bruckner 等（2019）](https://doi.org/10.1021/acs.est.9b03554)。本组据此计算的汇总图表按 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 分享。测试版原表、授权下载链接及路线和节点明细均未随仓库发布。

## 交互图谱 · FABIO 2013

[打开交互图谱](https://harryyoung10001.github.io/global_supply_chain_for_food/) · [进入全网干预](https://harryyoung10001.github.io/global_supply_chain_for_food/#network) · [下载节点与边表](https://github.com/HarryYoung10001/global_supply_chain_for_food/raw/refs/heads/main/outputs/food_graph.zip)

图谱包含 650,545 条跨地区贸易关系和 50,508 条生产关系，用于查看实物流向和模拟供应中断。图谱与上方 v2 研究使用不同版本、商品和样本，数字分开解读。

![全球粮食供应链全景](outputs/food_supply_world.png)

### 从巴西大豆开始

1. 在「供应链全景」搜索“巴西→中国”，点开大豆，查看中国大陆的进口来源和国内用途。
2. 固定大豆路径，再选择豆油，比较直接进口与国内压榨两种来源。
3. 在「全网干预」选择一条贸易边，对照供应受阻和第三国调货两种情景，查看各轮可用量与无冲击基准的差异。

首轮物量和冲击损失均为模型估计。图谱反映 2013 年的供给关系，无法追踪单批货物的实际去向。

### 使用与复现

- 下载 [离线 HTML](https://github.com/HarryYoung10001/global_supply_chain_for_food/raw/refs/heads/main/outputs/food_network.html)，在现代浏览器中直接打开。页面已内嵌数据和脚本。
- [操作与构建说明](scripts/food/README.md)介绍数据打包、浏览器测试和导出流程。[模型说明](scripts/food/MODEL.md)给出节点定义、计算公式和干预规则。
- 更新 `outputs/food_network.html` 并推送至 `main` 后，GitHub Actions 会将这个单文件发布到 Pages。

### 图谱数据来源

模型与输入来自 [Laber 等，Nature Food (2023)](https://doi.org/10.1038/s43016-023-00771-4) 发布的 [FABIO 2013 数据](https://github.com/L-MoNi/shock-propagation-food-supply/tree/c831901577deda2bc8cad7e5b1c8d12c4f63dcb1/input)，使用 [CC BY 4.0](data/fabio_2013/license.txt) 许可。本项目增加中文索引、稀疏矩阵打包、节点与边表及交互模拟。陆地轮廓来自 [Natural Earth](https://www.naturalearthdata.com/)，属于公共领域。

## 历史实验复现

已发布的 2013 年采购模拟保留[复现说明](outputs/food_strategy/复现说明.md)和[校验清单](outputs/food_strategy/manifest.json)。逐地区账本依赖 Git LFS。当前研究独立运行，无需下载该账本。

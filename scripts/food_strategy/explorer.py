"""Build the standalone study explorer with the environment used by games.py.

From the repository root run python -B scripts/food_strategy/explorer.py.
Only the two main game tables are read. There are no remote assets.
"""
import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[2] / "outputs" / "food_strategy"
REGIMES = ("NE", "joint", "global", "no", "share")
NAMES = {s[:3]: s[3:] for s in """
AGO安哥拉 ALB阿尔巴尼亚 ARE阿联酋 ARG阿根廷 ARM亚美尼亚 AUS澳大利亚 AUT奥地利 AZE阿塞拜疆
BEL比利时 BGD孟加拉国 BGR保加利亚 BIH波黑 BLZ伯利兹 BOL玻利维亚 BRA巴西 BWA博茨瓦纳
CAN加拿大 CHE瑞士 CHL智利 CHN中国大陆 CMR喀麦隆 COD刚果（金） COL哥伦比亚 CPV佛得角
CRI哥斯达黎加 CUB古巴 CYP塞浦路斯 CZE捷克 DEU德国 DNK丹麦 DOM多米尼加共和国 DZA阿尔及利亚
ECU厄瓜多尔 EGY埃及 ESP西班牙 EST爱沙尼亚 FRA法国 GBR英国 GEO格鲁吉亚 GRC希腊
GTM危地马拉 GUY圭亚那 HND洪都拉斯 HRV克罗地亚 HTI海地 HUN匈牙利 IDN印度尼西亚 IND印度
IRL爱尔兰 IRN伊朗 ISL冰岛 ISR以色列 ITA意大利 JAM牙买加 JOR约旦 JPN日本
KEN肯尼亚 KHM柬埔寨 KOR韩国 KWT科威特 LAO老挝 LBN黎巴嫩 LBY利比亚 LSO莱索托
LVA拉脱维亚 MAR摩洛哥 MDA摩尔多瓦 MEX墨西哥 MKD北马其顿 MLT马耳他 MMR缅甸 MOZ莫桑比克
MUS毛里求斯 MYS马来西亚 NAM纳米比亚 NGA尼日利亚 NIC尼加拉瓜 NLD荷兰 NOR挪威 NPL尼泊尔
OMN阿曼 PAK巴基斯坦 PAN巴拿马 PER秘鲁 PHL菲律宾 POL波兰 PRK朝鲜 PRT葡萄牙
PRY巴拉圭 ROU罗马尼亚 RUS俄罗斯 RWA卢旺达 SEN塞内加尔 SLV萨尔瓦多 SRB塞尔维亚 SVK斯洛伐克
SVN斯洛文尼亚 SWE瑞典 SWZ斯威士兰 SYR叙利亚 TGO多哥 THA泰国 TUN突尼斯 TUR土耳其
TWN中国台湾 TZA坦桑尼亚 UGA乌干达 UKR乌克兰 URY乌拉圭 USA美国 VEN委内瑞拉 VNM越南
YEM也门 ZAF南非 ZMB赞比亚 ZWE津巴布韦
""".split()}


def extract():
    """Preserve full precision and use the solver's flags for all/any counts."""
    data = []
    for crop in ("maize", "soy"):
        df = pd.read_parquet(BASE / f"games_{crop}.parquet")
        assert (df.crop == crop).all() and (df.variant == "main").all()
        assert (df.h == 10).all() and (df.a == 2).all() and (df.grid == 3).all()
        assert set(df.category) == {"tight", "slack"}
        assert set(df.objective) == {"raw", "prod", "terminal"}
        assert not df.duplicated(["case", "objective", "regime"]).any()
        for (case, obj), group in df.groupby(["case", "objective"], sort=True):
            rows = {r.regime: r for r in group.itertuples()}
            r = rows["NE"]
            assert bool(r.eligible_PE) == (r.solutions > 0)
            a, b = r.players.split("|")
            assert all(k in NAMES for k in (a, b, r.source, r.shared))
            item = dict(id=case, crop=crop, obj=obj, cat=r.category, a=a, b=b,
                        src=r.source, alt=r.shared, shock=r.shock_t / r.h,
                        n=r.profiles, tests={}, values={})
            for name in REGIMES:
                row = rows[name]
                if not row.solutions:
                    assert name == "NE" and pd.isna(row.g) and pd.isna(row.local)
                    item["values"][name] = None
                    continue
                val = dict(g=row.g, l=row.local, a=row.A, b=row.B, count=row.solutions)
                if obj != "prod":
                    val.update(tons=getattr(row, obj + "_t"),
                               pair=getattr(row, obj + "_local_t"))
                item["values"][name] = val
            for ref in ("no", "share"):
                if not r.solutions:
                    item["tests"][ref] = None
                    continue
                x = getattr(r, ref + "_lgain")
                y = getattr(r, ref + "_gharm")
                check = {k: bool(getattr(r, ref + "_" + k)) for k in ("all", "any", "rep")}
                assert int(check["all"]) <= int(check["rep"]) <= int(check["any"])
                assert abs(rows[ref].local - r.local - x) < 1e-14
                assert abs(r.g - rows[ref].g - y) < 1e-14
                item["tests"][ref] = dict(**check, x=x, y=y)
            data.append(item)
        assert len(df[df.regime == "NE"]) == 3 * df.case.nunique()
    return data


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>进口国保供与全球短缺 · 粮食供应网络研究</title>
<style>
:root{--ink:#132e42;--dim:#506477;--line:#d8e1e5;--teal:#076b63;--red:#b3382c;--paper:#fff;--bg:#f1f5f5}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}
main{max-width:1344px;margin:auto;padding:26px 3.6vw 44px}
header{display:flex;align-items:center;justify-content:space-between;gap:20px}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(25px,3vw,36px);letter-spacing:.04em;line-height:1.4}
h2{font-size:18px} h3{font-size:16px} .kicker{color:var(--teal);font-size:13px;font-weight:700;letter-spacing:.1em}
p,.muted,small{color:var(--dim);font-size:13px}header p{font-size:14px;max-width:490px}
.controls,.numbers{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.controls{margin:20px 0 16px}
label{display:block;color:var(--dim);font-size:13px;font-weight:600;min-width:0}
select,button{color:var(--ink);background:white;cursor:pointer;border:1px solid #b8c9ce;border-radius:6px;padding:8px;font:inherit}
select{display:block;font-size:15px;font-weight:500;margin-top:4px;width:100%}
select:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid #068479;outline-offset:3px}
.numbers{background:#17374a;color:white;border-radius:12px;gap:0;padding:15px 0}
.numbers>div{padding:0 20px;border-left:1px solid #456072}.numbers>div:first-child{border:0}
.numbers b{display:inline-block;font-size:28px;line-height:1.35;padding-right:7px}.numbers small,.numbers span{color:#cee0e5;font-size:13px}
.numbers>div:nth-child(2) b{color:#ffbc9c}
.split{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(340px,1fr);gap:16px;margin-top:16px}
.panel{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:19px 22px;min-width:0}
.legend,.row{display:flex;gap:10px 18px;align-items:center;flex-wrap:wrap}.row{justify-content:space-between}
.legend{font-size:12px;color:var(--dim);margin:8px 0 6px;gap:5px 14px}
.legend i{width:10px;height:10px;background:var(--c);border-radius:50%;display:inline-block;margin-right:5px}
#plot{display:block;width:100%;height:314px;overflow:visible}
#plot text{font:11px system-ui;fill:#516475}
#plot circle[data-id]{cursor:pointer}#plot circle[data-id]:hover{stroke:#132e42;stroke-width:2}
#tip{position:fixed;pointer-events:none;z-index:2;max-width:270px;background:#132e42;color:white;padding:8px 12px;font-size:13px;border-radius:6px;box-shadow:0 6px 14px #1233}
#side h2{margin:12px 0 2px}
#callout{margin:12px 0;padding:12px;border-radius:7px;background:#eff5f6}
#callout p{margin-top:4px;color:#324c5c}
#side select{font-size:14px}
.strong{color:var(--red)}.good{color:var(--teal)}
#side p{line-height:1.75}#side .row{margin-top:14px}
button{font-size:12px;padding:5px 9px}
button:hover{background:#e9f3f3}
.strip{padding-top:9px;border-top:1px solid var(--line);font-size:13px;line-height:1.9;overflow-wrap:anywhere}
.bottom{margin-top:16px}
table{border-collapse:collapse;text-align:right;width:100%;white-space:nowrap;font-size:14px}
th,td{padding:10px 12px;border-bottom:1px solid var(--line)}
th{font-size:13px;color:var(--dim);font-weight:600;background:#f1f5f6}
th:first-child,td:first-child{text-align:left;position:sticky;left:0;background:inherit}
thead tr{background:#f1f5f6}tbody tr{background:white}
tbody tr:first-child{background:#e9f6f2;font-weight:600}tr.ref{background:#fff4e7}
.scroll{overflow:auto;margin:14px 0 10px}
details{margin-top:14px;font-size:14px}
summary{cursor:pointer;font-weight:600;color:var(--teal)}
details p{margin:8px 0}code{overflow-wrap:anywhere}
@media(max-width:950px){.split{grid-template-columns:1fr}.numbers>div{padding:0 14px}header{display:block}header p{margin-top:6px}}
@media(max-width:700px){main{padding:20px 12px}.controls,.numbers{grid-template-columns:1fr 1fr}.controls{gap:9px}.panel{padding:14px}.numbers{row-gap:13px}.numbers b{font-size:23px}.numbers>div:nth-child(3){border:0}select{font-size:14px}.numbers small,.numbers span{font-size:12px}#plot{height:280px}}
</style></head>
<body><main>
<header><div><div class="kicker">粮食供应网络研究　/　2013 年网络模拟</div>
<h1>进口国保供与全球短缺</h1></div>
<p>当两个进口国同时调整订单，何时能减轻参与国合计损失，却加重全球损失？选择同一目标与参照，查看十轮平均结果。</p></header>
<section class="controls" aria-label="对照条件">
<label>作物链<select id="crop"><option value="maize">玉米 → 禽肉</option><option value="soy">大豆 → 猪肉</option></select></label>
<label>共同供应商额度<select id="cat"><option value="tight">紧张组 · tight</option><option value="slack">宽松组 · slack</option></select></label>
<label>决策目标<select id="obj"><option value="terminal">终端保供</option><option value="prod">生产稳定</option><option value="raw">原料保供</option></select></label>
<label>首期参照<select id="base"><option value="no">不补购</option><option value="share">按既有份额补购</option></select></label>
</section>
<section id="stats" class="numbers" aria-live="polite"></section>
<div class="split">
<section class="panel">
<h2>分散采购的结果分布</h2>
<p id="subtitle"></p>
<div class="legend">
<span><i style="--c:#b3382c"></i>参与国改善、全球恶化</span><span><i style="--c:#08796d"></i>两者均改善</span>
<span><i style="--c:#71869e"></i>其他或持平</span><span><i style="--c:white;border:2px solid #142f44"></i>已选情景</span>
</div>
<svg id="plot" role="img" aria-label="横轴向右为参与国改善，纵轴向上为全球恶化。右上象限为冲突。可在国家对列表查看每个点。"></svg>
<div id="tip" hidden></div>
<p>每点代表一个有纯均衡的情景。点击圆点或用国家对列表切换。两轴采用对称对数刻度，按所选样本调整范围。差值绝对值不超过容差时归零，重合点未错开。</p>
</section>
<section class="panel" id="side">
<label>进口国对 · 受阻来源<select id="case"></select></label>
<div id="detail" aria-live="polite"></div>
<div class="row"><button id="prev">← 上一个</button><button id="next">下一个 →</button><button id="pick">查看冲突样例</button></div>
</section>
</div>
<section class="panel bottom">
<div class="row"><h2>同一国家对的三种制度与两项参照</h2><span class="muted" id="metric"></span></div>
<p id="tableNote"></p>
<div class="scroll"><table><thead id="th"></thead><tbody id="tb"></tbody></table></div>
<p id="extra"></p>
<details><summary>样本、指标与可复核范围</summary>
<p>基于 2013 年 FABIO 生产贸易网络的假设冲击。两个买方来自同一受阻来源，原交付量各减少 20%，当季收成固定。首期同时下单一次，之后九期执行相同的按份额补购规则。十轮是模型窗口，不能按十个自然年解读。</p>
<p>同一对进口国在不同受阻来源下分别计数。两条原贸易边的年流量均至少 1 万吨，买方须有相应生产环节与备选路线。紧张组要求共享渠道的潜在申请合计超过供给额度，并通过相对门槛。宽松组不存在超额渠道。每种作物保留全部合格紧张情景，按固定随机种子 821 抽取等量宽松对照。组间占比不能外推至全部贸易关系。</p>
<p>原料与终端损失率用同一产品正缺口之和除以相应范围内的无冲击可用量。生产损失先在工序内按基准产量加权，再对各工序等权平均。两国合计改善不保证每一国都改善。图表统一使用百万分之一作为损失率单位，1 ppm 等于 0.0001 个百分点。显示值经舍入，冲突判定使用原表中未舍入的结果，容差为 0.0001 ppm。</p>
<p>单方偏离检查限于三档申请及既有份额组成的有限策略集合。两种协调方案只能改变相同买方的订单。多解时展示与既有份额订单归一化距离最近的一组，若距离并列取枚举顺序首组。纯均衡不存在时保留情景并标为缺失，冲突占比只对有纯均衡的情景计算。所有均衡与至少一个均衡给出两种判据，不代表概率区间或统计置信区间。</p>
<p>内嵌数据来自 <code>games_maize.parquet</code> 与 <code>games_soy.parquet</code> 的主情景。筛选与结算见 <code>season.py</code>，均衡判据与代表解见 <code>games.py</code>。模型不能识别实际采购决策或政策因果效应。</p>
</details></section>
</main><script>
'use strict';
const DATA=__DATA__, NAMES=__NAMES__;

const $=id=>document.getElementById(id), val=id=>$(id).value;
const PPM=1e6, EPS=1e-10, label={NE:'分散采购',joint:'联合采购',global:'全球协调',no:'首期不补购',share:'首期按份额补购'};
const compact=(x,n=4)=>Number(x.toPrecision(n)).toLocaleString('zh-CN',{maximumSignificantDigits:n,useGrouping:false});
const fmt=x=>x==null?'—':compact(x*PPM,6);
const num=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
const zero=x=>Math.abs(x)<=EPS?0:x;
const signed=x=>x==null?'—':(zero(x)>0?'+':'')+compact(zero(x)*PPM,5);
const pct=(a,b)=>b?(a/b*100).toFixed(1)+'%':'—';
const name=r=>NAMES[r.a]+' × '+NAMES[r.b];
const ref=()=>val('base'), test=r=>r.tests[ref()];
const tuple=r=>name(r)+' · '+NAMES[r.src];
const title=r=>r.a+' / '+r.b+' · '+tuple(r);
const selected=()=>rows.find(r=>r.id===val('case'));
const product=()=>val('obj')==='prod'?'生产链':val('obj')==='terminal'?(val('crop')==='maize'?'禽肉':'猪肉'):(val('crop')==='maize'?'玉米':'大豆');
let rows=[],points=[],target='',coords=new Map();
function stat(caption,value,total,desc){
  return '<div><div>'+caption+'</div><b>'+value+'</b><span>/ '+total+'</span><div><small>'+desc+'</small></div></div>';
}
function update(){
  const last=val('case');
  rows=DATA.filter(r=>r.crop===val('crop')&&r.cat===val('cat')&&r.obj===val('obj'));
  rows.sort((a,b)=>a.a.localeCompare(b.a)||a.b.localeCompare(b.b)||a.src.localeCompare(b.src));
  points=rows.filter(test);
  const total=rows.length,n=points.length, count=k=>points.filter(r=>test(r)[k]).length;
  const all=count('all'), any=count('any'), rep=count('rep');
  $('stats').innerHTML=stat('有纯均衡',n,total,'筛选后的全部情景')+
    stat('所有纯均衡均冲突',all,n,pct(all,n)+' · 有纯均衡的情景')+
    stat('至少一个纯均衡冲突',any,n,pct(any,n)+' · 其中部分冲突 '+(any-all)+' 个')+
    stat('无纯均衡',total-n,total,'保留记录，散点图不绘制');
  $('subtitle').textContent=product()+'损失率相对'+label[ref()]+'的差值，单位 ppm。代表解中 '+rep+' / '+n+' 个情景冲突。';
  let choices=points.filter(r=>test(r).rep);
  if(!choices.length) choices=points.filter(r=>test(r).any);
  choices.sort((a,b)=>test(b).y-test(a).y);
  target=choices[0]?.id||'';
  $('pick').disabled=!target;
  $('pick').textContent=target?'查看冲突样例':'本组无冲突';
  $('case').replaceChildren(...rows.map(r=>new Option(title(r)+(!test(r)?' · 无纯均衡':test(r).all?' · 均冲突':test(r).any?' · 部分冲突':''),r.id)));
  $('case').value=rows.some(r=>r.id===last)?last:target||points[0]?.id||rows[0].id;
  draw(); detail();
}
function axis(values,extent,reverse=false){
  // A symmetric log1p transform retains the exact origin. Ticks show original ppm.
  const v=values.map(x=>Math.abs(zero(x))*PPM).filter(x=>x>0).sort((a,b)=>a-b);
  const amp=Math.max(...v,EPS*PPM*10), mid=v[Math.floor(v.length/2)]||amp;
  const t=Math.max(EPS*PPM,Math.min(amp/10,mid/4));
  const trans=x=>Math.sign(x)*Math.log1p(Math.abs(x)/t);
  const scale=x=>(1+(reverse?-1:1)*trans(x)/(trans(amp)*1.08))*extent/2;
  const ticks=[0], space=reverse?24:49;
  let last=Infinity;
  for(let i=Math.floor(Math.log10(amp));i>=-4;i--){
    for(const mult of [5,2,1]){
      const z=mult*10**i, d=Math.abs(scale(z)-scale(0));
      if(z<=amp*1.01 && last-d>=space && d>=space*.8){
        ticks.push(z,-z);last=d;
      }
    }
  }
  return {ticks,scale};
}
function tick(t){
  if(!t)return '0';
  const a=Math.abs(t), s=a<.01||a>=10000?a.toExponential(0).replace('e+','e'):compact(a);
  return (t<0?'−':'')+s;
}
function draw(){
  const svg=$('plot'),w=svg.clientWidth,h=svg.clientHeight;
  if(!w||!points.length)return;
  const left=51,top=28,right=w-23,bottom=h-47,W=right-left,H=bottom-top;
  const ax=axis(points.map(r=>test(r).x),W), ay=axis(points.map(r=>test(r).y),H,true);
  const X=v=>left+ax.scale(v), Y=v=>top+ay.scale(v),cx=X(0),cy=Y(0);
  let buf=`<rect x="${left}" y="${top}" width="${W}" height="${H}" fill="#f5f8fa"/>
    <rect x="${cx}" y="${top}" width="${W/2}" height="${H/2}" fill="#fff1eb"/>
    <rect x="${cx}" y="${cy}" width="${W/2}" height="${H/2}" fill="#e6f5f1"/>
    <text x="${left}" y="13" style="font-size:12px;font-weight:bold">全球损失增加 ↑</text>
    <text x="${right}" y="${h-5}" text-anchor="end" style="font-size:12px;font-weight:bold">参与国合计损失减少 →</text>`;
  for(const t of ax.ticks){
    const x=X(t);
    buf+=`<line x1="${x}" x2="${x}" y1="${top}" y2="${bottom}" stroke="${t?'#dce5e6':'#6e8594'}"/>
      <text x="${x}" y="${bottom+18}" text-anchor="middle">${tick(t)}</text>`;
  }
  for(const t of ay.ticks){
    const y=Y(t);
    buf+=`<line x1="${left}" x2="${right}" y1="${y}" y2="${y}" stroke="${t?'#dce5e6':'#6e8594'}"/>
      <text x="${left-8}" y="${y+4}" text-anchor="end">${tick(t)}</text>`;
  }
  coords.clear();
  for(const r of points){
    const q=test(r), x=X(zero(q.x)*PPM),y=Y(zero(q.y)*PPM);
    const c=q.rep?'#b3382c':q.x>EPS&&q.y< -EPS?'#08796d':'#71869e';
    coords.set(r.id,[x,y]);
    buf+=`<circle cx="${x}" cy="${y}" r="4" data-id="${r.id}" fill="${c}" fill-opacity=".72" stroke="#fff" stroke-width=".55"/>`;
  }
  svg.innerHTML=buf+'<circle id="ring" r="8" fill="none" stroke="#142f44" stroke-width="2.2" pointer-events="none"/>';
  highlight();
}
function highlight(){
  const p=coords.get(val('case')), ring=$('ring');
  if(!ring)return;
  ring.style.visibility=p?'visible':'hidden';
  if(p){ring.setAttribute('cx',p[0]);ring.setAttribute('cy',p[1])}
}
function detail(){
  const r=selected(), v=r.values, q=test(r), base=v[ref()], ne=v.NE;
  highlight(); $('tip').hidden=true;
  const verdict=!q?'未找到纯策略均衡':q.all?'所有纯均衡都出现冲突':q.any?'仅部分纯均衡出现冲突':'所有纯均衡都未出现冲突';
  const sample=!q?'全部 '+r.n+' 种订单组合均有单方改进机会。其余制度与参照仍可比较，缺失项显示为长横线。':
    '共 '+r.n+' 种订单组合，找到 '+ne.count+' 个纯均衡。'+(ne.count>1?'散点仅展示其中一个。':'');
  const rate=(v,up,down)=>zero(v)===0?'持平':(v>0?up:down)+' <b>'+compact(Math.abs(v)*PPM,5)+'</b>&nbsp;ppm';
  const result=q?`<p>代表解中，参与国合计损失率${rate(q.x,'下降','上升')}，全球损失率${rate(q.y,'上升','下降')}。</p>`:'';
  let mass='';
  if(ne&&val('obj')!=='prod'){
    const change=x=>Math.abs(x)<.005&&x!==0?compact(x,3):num(x);
    const d=x=>Math.abs(x)<1e-7?'0':(x>0?'+':'')+change(x);
    mass=`<p>相对${label[ref()]}，${product()}缺口变化量为参与国 ${d(ne.pair-base.pair)} 吨，其他市场 ${d((ne.tons-ne.pair)-(base.tons-base.pair))} 吨，全球 ${d(ne.tons-base.tons)} 吨。正值表示缺口扩大。</p>`;
  }else if(val('obj')==='prod')mass='<p>工序使用不同的物量单位，生产目标仅比较损失率。</p>';
  $('detail').innerHTML=`<h2>${name(r)}</h2>
    <p>受阻来源为${NAMES[r.src]}，共同备选为${NAMES[r.alt]}。首批合计受阻 ${num(r.shock)}&nbsp;吨。</p>
    <div id="callout"><h3 class="${q?.all?'strong':''}">${verdict}</h3>
    <p>${sample}</p>${result}</div>${mass}
    <div class="strip"><span class="muted">情景编号　</span><code>${r.id}</code></div>`;
  $('metric').textContent=product()+'损失率与变化量 · ppm';
  $('tableNote').textContent='两国各自、参与国合计和全球四列为损失率，越低越好。最后两列相对橙色参照计算。两列同时为正且超过容差时，代表解出现冲突。';
  $('th').innerHTML='<tr>'+['制度或参照','解数',NAMES[r.a],NAMES[r.b],'参与国合计','全球','参与国改善','全球恶化'].map(k=>'<th scope="col">'+k+'</th>').join('')+'</tr>';
  $('tb').innerHTML=Object.entries(label).map(([key,s])=>{
    const z=v[key],diff=z?[base.l-z.l,z.g-base.g]:[];
    const cells=z?[['no','share'].includes(key)?'不适用':z.count,fmt(z.a),fmt(z.b),fmt(z.l),fmt(z.g),...diff.map(signed)]:[0,'—','—','—','—','—','—'];
    return '<tr class="'+(key===ref()?'ref':'')+'"><td>'+s+'</td>'+cells.map((k,i)=>'<td class="'+(i>=5&&diff[0]>EPS&&diff[1]>EPS?'strong':'')+'">'+k+'</td>').join('')+'</tr>';
  }).join('');
  $('extra').textContent='有多组均衡或并列最优时，仅列最接近既有份额订单的代表解。解数为 0 时缺少可比的损失值。两国各自的损失率使用各自的分母，合计指标按基准规模计算。';
}
function choose(id){$('case').value=id;detail()}
function step(n){let s=$('case');s.selectedIndex=(s.selectedIndex+n+rows.length)%rows.length;detail()}
$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);$('pick').onclick=()=>{if(target)choose(target)};
$('case').onchange=detail;
for(const id of ['crop','cat','obj','base'])$(id).onchange=update;
$('plot').onclick=e=>{if(e.target.dataset.id)choose(e.target.dataset.id)};
$('plot').onpointermove=e=>{
  const r=rows.find(r=>r.id===e.target.dataset.id),tip=$('tip');
  tip.hidden=!r;
  if(!r)return;
  const q=test(r);
  tip.innerHTML=tuple(r)+'<br>参与国改善 '+signed(q.x)+' ppm<br>全球恶化 '+signed(q.y)+' ppm';
  tip.style.left=Math.max(4,Math.min(innerWidth-tip.offsetWidth-8,e.clientX+14))+'px';
  tip.style.top=(e.clientY+tip.offsetHeight+20<innerHeight?e.clientY+14:e.clientY-tip.offsetHeight-14)+'px';
};
$('plot').onpointerleave=()=>{$('tip').hidden=true};
window.addEventListener('resize',draw);
update();
</script></body></html>"""


def build():
    data = extract()

    def encode(x):
        return json.dumps(x, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).replace("<", r"\u003c")

    html = PAGE.replace("__DATA__", encode(data)).replace("__NAMES__", encode(NAMES))
    path = BASE / "explorer.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    print(f"{len(data)} case-objectives from {len({d['id'] for d in data})} scenarios.")
    print(path.name, path.stat().st_size, "bytes")


if __name__ == "__main__":
    build()

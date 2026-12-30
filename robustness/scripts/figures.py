"""Make the aggregate report graphics. No bilateral flows in these figures."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import PercentFormatter
from network import OUT

FIG = OUT.parent/"figures"
FIG.mkdir(exist_ok=True)
for f in [Path("C:/Windows/Fonts/msyh.ttc"), Path("C:/Windows/Fonts/msyhbd.ttc")]:
    if f.exists():
        font_manager.fontManager.addfont(str(f))
ink, teal, orange, gray, ice = "#152E43", "#00766D", "#BD501E", "#627786", "#DDE8ED"
plt.rcParams.update({"font.family":"sans-serif","font.sans-serif":["Microsoft YaHei",
    "Noto Sans CJK SC","SimHei","DejaVu Sans"],"font.size":9,"text.color":ink,
    "axes.labelcolor":ink, "xtick.color":gray, "ytick.color":gray,"axes.spines.top":False,
    "axes.spines.left":False, "axes.spines.right":False,"axes.edgecolor":ice,
    "xtick.major.size":0,"ytick.major.size":0,"axes.titleweight":"bold","pdf.fonttype":42,
    "axes.unicode_minus":False, "axes.titlepad":11})


def guides(ax, y=True):
    ax.set_axisbelow(True)
    ax.grid(axis="y" if y else "x",color=ice,lw=.75)
    if y:
        ax.yaxis.set_major_formatter(PercentFormatter(1,0))


def save(fig, name):
    fig.savefig(FIG/(name+".pdf"),bbox_inches="tight",pad_inches=.04)
    fig.savefig(FIG/(name+".png"),bbox_inches="tight",pad_inches=.04,dpi=190)
    plt.close(fig)


def structure():
    g=pd.read_csv(OUT/"structure.csv")
    fig,(ax,b)=plt.subplots(1,2,figsize=(8.65,2.67),gridspec_kw={"width_ratios":[1.04,1],"wspace":.28})
    ax.set_title("A    进入生产的比例越高，漏算通常越多",loc="left",fontsize=10)
    ax.scatter(g.intermediate,g.omitted,s=10,c=teal,alpha=.32,edgecolors="none")
    ax.set(xlabel="首轮流向生产工序的比例",ylabel="合并两张单层图后漏算的损失",xlim=(-.02,1.02),
           ylim=(-.013,.65),yticks=[0,.2,.4,.6],xticks=np.linspace(0,1,5))
    ax.xaxis.set_major_formatter(PercentFormatter(1,0))
    guides(ax)
    b.set_title("B    保留一次跨境路径后，误差收窄",loc="left",fontsize=10)
    bins=pd.cut(g.intermediate,[-.001,.1,.5,.9,1.001])
    parts=g.groupby(bins,observed=True)[["omitted","tail"]].mean()*100
    y = np.arange(4)
    for i,(var,color,label) in enumerate([("omitted",orange,"两张单层图合并"),("tail",teal,"允许一次跨境")]):
        bar=b.barh(y+(.13 if i else -.13),parts[var],height=.24,color=color,label=label)
        b.bar_label(bar,labels=[(f"{z:.2f}%" if z<1 else f"{z:.1f}%") for z in parts[var]],
                    padding=3,fontsize=8,color=color)
    b.set(yticks=y,yticklabels=["≤10%","10–50%","50–90%",">90%"],xlim=(0,41),xticks=[0,10,20,30,40],
          xlabel="平均漏算比例")
    b.xaxis.set_major_formatter(PercentFormatter(100,0))
    b.invert_yaxis()
    guides(b,False)
    b.legend(loc="upper right",frameon=False,fontsize=8.5,handlelength=1.1)
    save(fig,"structure")


def rankings():
    s=pd.read_csv(OUT/"node_stress.csv").query("spec=='tonnes' and budget=='10pct'")
    fig,(a,b)=plt.subplots(1,2,figsize=(8.65,2.72),gridspec_kw={"width_ratios":[1.1,1],"wspace":.32})
    a.set_title("A    同一次削减，规模误差与选择损失不同",loc="left",fontsize=10)
    x=1-s.level_A
    y=1-s.capture_A
    a.fill_between([.05,.65],-.01,.05,color="#E0F3EE",zorder=-2)
    a.axhline(.05,ls="--",color=gray,lw=.7)
    a.axvline(.05,ls="--",color=gray,lw=.7)
    a.scatter(x,y,s=15,alpha=.55,c=np.where(y>.05,orange,teal),edgecolors="none")
    a.set(xlim=(-.01,.65),ylim=(-.012,.42),xticks=[0,.2,.4,.6],xlabel="合并两张单层图后漏算的损失",
          ylabel="关键节点排序造成的捕获率损失",yticks=[0,.1,.2,.3,.4])
    guides(a)
    a.xaxis.set_major_formatter(PercentFormatter(1,0))
    a.text(.075,.358,"误差均超 5% 的有 34 组",fontsize=8.5,color=orange)
    a.annotate("另有 225 组\n仅规模误差超 5%",xy=(.28,.026),xytext=(.097,.188),
               arrowprops=dict(arrowstyle="->",color=teal),color=teal,fontsize=8)
    b.set_title("B    关键节点受冲击后，全球还能供应多少？",loc="left",fontsize=10)
    curve=pd.read_csv(OUT/"robustness_curves.csv")
    for model,label,color,mark in [("random","随机选择",gray,"o"),("T","按贸易图",orange,"^"),
                                    ("P","按生产图","#587CB0","s"),("F","按完整图",teal,"o")]:
        d=curve[(curve.model==model)&(curve.budget<=.20)].groupby("budget").R_full.mean()
        b.plot([0,*d.index],[1,*d],lw=1.65,ms=3.3,marker=mark,color=color,label=label)
    b.set(xlim=(-.003,.203),ylim=(.8,1.005),xlabel="受冲击节点占比",yticks=[.8,.85,.9,.95,1],
          xticks=[0,.05,.1,.15,.2])
    guides(b)
    b.xaxis.set_major_formatter(PercentFormatter(1,0))
    b.legend(ncol=2,loc="center right",bbox_to_anchor=(1,.63),frameon=False,fontsize=8,handlelength=1.3)
    save(fig,"ranking")


def severity():
    s=pd.read_csv(OUT/"edge_summary.csv")
    fig,(a,b)=plt.subplots(1,2,figsize=(8.65,2.55),gridspec_kw={"wspace":.29})
    a.set_title("A    完全断供的排序能否用于部分减供？",loc="left",fontsize=10)
    for reserve,color,m in [(0,ink,"o"),(.05,"#587CB0","s"),(.1,teal,"o"),(.2,orange,"^")]:
        u=s[s.reserve==reserve]
        a.plot(u.cut,u.capture_cut,color=color,marker=m,lw=1.8,ms=4.5,label=f"备用 {reserve:.0%}")
    a.set(xlim=(.065,1.035),ylim=(.70,1.02),yticks=[.7,.8,.9,1],xticks=[.1,.2,.5,1],
          xlabel="单条边削减比例",ylabel="按完全断供排序的损失捕获率")
    a.xaxis.set_major_formatter(PercentFormatter(1,0))
    guides(a)
    a.legend(ncol=2,loc="lower right",frameon=False,fontsize=8,columnspacing=1,handlelength=1.3)
    b.set_title("B    备用 10%、减供 20% 时的五种排序",loc="left",fontsize=10)
    u=s[(s.reserve==.1)&(s.cut==.2)].iloc[0]
    vals=u[["capture_volume","capture_cut","capture_T","capture_q","capture_P"]].to_numpy()
    bar=b.barh(np.arange(5),vals*100,height=.55,color=[gray,orange,gray,teal,teal])
    b.set(xlim=(0,116),yticks=range(5),yticklabels=["基准流量","完全断供","直接食用","剩余原料缺口","买方国内生产"],
          xticks=[0,25,50,75,100],xlabel="损失捕获率")
    b.bar_label(bar,labels=[f"{v:.1%}" for v in vals],padding=3,fontsize=8.4)
    b.invert_yaxis()
    b.xaxis.set_major_formatter(PercentFormatter(100,0))
    guides(b,False)
    save(fig,"severity")


if __name__=="__main__":
    structure()
    rankings()
    severity()

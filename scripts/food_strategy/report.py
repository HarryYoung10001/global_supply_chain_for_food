"""Render the local study. Transform Markdown and pre-render KaTeX without a CDN."""
from pathlib import Path
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin
from urllib.parse import unquote
from bs4 import BeautifulSoup
import re, json, base64, subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'outputs/food_strategy'
KATEX = ROOT.parent/'Review/HTML/assets/katex'
CHAPTERS = [
    ('overview','00','研究结论','README.md'),
    ('prior','01','文献与原报告','01_文献与原报告复核.md'),
    ('model','02','统一模型','02_统一模型与计量口径.md'),
    ('theory','03–04','博弈与命题','03_04_博弈与命题.md'),
    ('evidence','05','网络模拟','05_真实网络与机制检验.md'),
    ('history','06','历史事件','06_历史事件检验.md'),
    ('extra','附录','政策与食用量','06b_政策与食用量.md'),
    ('replication','复算','数据与代码','复现说明.md'),
]
CSS = """
:root{--ink:#172f37;--sea:#006d66;--red:#a54428;--line:#d3dedb;--sub:#4c6468;--bg:#f8f7f2}
*{box-sizing:border-box}html{scroll-padding:40px}body{margin:0;color:var(--ink);font:16px/1.92 'Microsoft YaHei UI','PingFang SC',sans-serif;background:var(--bg);font-variant-numeric:tabular-nums}
#track{position:fixed;left:0;top:0;height:3px;background:#dc8159;width:0;z-index:10}
a{color:var(--sea);text-decoration-thickness:1px;text-underline-offset:4px}a:hover{color:var(--red)}
aside{width:225px;position:fixed;top:0;bottom:0;background:#103841;color:#eef8f7;padding:42px 18px;overflow:auto}
aside strong{display:block;padding:0 12px;font:700 22px/1.5 'SimSun',serif}
aside small{display:block;padding:0 12px;margin:8px 0 30px;color:#aad6cd;letter-spacing:2px}
aside a{font-size:14px;display:block;padding:9px 10px;text-decoration:none;color:#deefec;margin-bottom:3px;border-radius:5px}
nav span{display:inline-block;width:53px;font-size:12px;color:#a2c5c4}
aside a.current,aside a:hover{color:white;background:#28606a}aside .jump{border:1px solid #779c9b;margin:28px 5px 10px;text-align:center}
main{margin-left:225px}.body{max-width:1040px;margin:auto;padding:45px 56px 120px}
section{margin-top:80px;padding-top:32px;border-top:2px solid #76a39b;min-width:0}
section#overview{margin-top:20px;border:0}section#overview h1:first-of-type{display:none}
.cover{background:#fff;border:1px solid var(--line);padding:40px 44px;border-radius:12px;border-top:6px solid var(--sea)}
.tag,.chapter{font-size:13px;letter-spacing:1.6px;color:var(--sea);font-weight:700}
h1,h2,h3,.headline{font-family:'Source Han Serif SC','Songti SC','SimSun',serif;font-weight:700;line-height:1.48;margin:30px 0 18px}
.headline{font-size:clamp(30px,3vw,46px);margin:12px 0 16px}h1{font-size:32px;margin-top:12px}
h2{font-size:25px;margin-top:44px}h3{font-size:21px;margin-top:34px}
p,li{overflow-wrap:anywhere}p{margin:14px 0}li{margin:8px 0}ul,ol{padding-left:1.6em}
b,strong{color:#0d534f}aside strong{color:white}.deck{color:var(--sub);font-size:17px}
figure{margin:25px 0 20px;padding:24px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
figcaption{font-weight:700;font-size:16px;margin-bottom:14px}
.flow{display:grid;grid-template-columns:120px 1fr 94px;align-items:center;gap:10px;margin:12px 0;font-size:14px}
.flow div{display:flex;align-items:center;gap:9px}.flow i{display:block;height:18px;border-radius:3px;background:var(--sea)}
.flow.harm i{background:#bd5738}.flow.harm b,.harm strong{color:var(--red)}
.flow.total{font-weight:700;border-top:1px dashed #cbd6d3;padding-top:12px}
.flow b{text-align:right;font-size:17px}figcaption span,.hint{font-size:13px;color:var(--sub);font-weight:400;display:block}
.btn{display:inline-block;border-radius:5px;background:var(--sea);padding:9px 18px;color:white;text-decoration:none;margin:4px 12px 4px 0;font-size:15px}
.btn:hover{background:#12454b;color:white}
.chapter a{font-weight:400;float:right;letter-spacing:normal}
.scroll,pre,.math.block,.katex-display{overflow:auto;max-width:100%}
.scroll{border:1px solid var(--line);background:white;border-radius:7px;margin:20px 0}
table{font-size:14px;line-height:1.7;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:11px 13px;min-width:5em;vertical-align:top;border-bottom:1px solid #e0e6e4}
th{background:#dfebe7;text-align:left;color:#194c4c;min-width:6.8em}td{max-width:41em}tbody tr:last-child td{border-bottom:0}
tbody tr:hover{background:#f4faf7}tbody tr:nth-child(even){background:#f8faf9}
pre{background:#183740;color:#e3f4ed;line-height:1.75;border-radius:6px;padding:17px}
code{font-family:Consolas,'Microsoft YaHei',monospace;font-size:.9em}p code,li code,td code{background:#e5eeeb;border-radius:3px;padding:2px 4px;word-break:break-all}
blockquote{margin:22px 0;border-left:4px solid #c06740;padding:1px 18px;background:#fff1e7}
.math.block{background:#fff;border-radius:5px;padding:5px 12px;line-height:1.5}
body .katex{font-size:1.09em}.katex-display{padding:6px 2px}.math.inline{display:inline-block;vertical-align:middle;max-width:100%;overflow-x:auto;overflow-y:hidden;padding:1px 0}
.katex-display>.katex{min-width:max-content}.katex-display>.katex>.base{margin-inline:2.6em}
.submenu{display:flex;flex-wrap:wrap;gap:7px 20px;font-size:13px;color:var(--sub);line-height:1.6;margin-bottom:24px}
.submenu a{text-decoration:none;font-weight:400}
@media(max-width:950px){aside{position:static;width:100%;padding:15px 18px}aside small,aside .jump,aside strong{display:none}nav{display:flex;overflow-x:auto;gap:10px;white-space:nowrap}nav span{width:auto;margin-right:7px}nav a{margin:0;padding:5px}main{margin-left:0}.body{padding:24px}section{margin-top:50px}}
@media(max-width:570px){.body{padding:14px}.cover{padding:19px}body{font-size:15px}h1{font-size:26px}h2{font-size:22px}h3{font-size:19px}.flow{grid-template-columns:84px 1fr 70px;gap:6px;font-size:13px}.flow b{font-size:15px}td,th{min-width:7.4em;padding:8px}.deck{font-size:15px}}
@media print{aside,.btn,#track,.submenu,.chapter a{display:none}body{font-size:10pt;background:white}main{margin:0}.body{padding:0}.cover{padding:12pt}section{break-before:page}#overview{break-before:auto}tr,h2,h3{break-inside:avoid}h2,h3{break-after:avoid}table{font-size:8pt}th,td{min-width:auto;padding:4px}.scroll,pre{overflow:visible}pre{white-space:pre-wrap}}
"""
COVER = """<header class="cover">
<div class="tag">粮食生产与贸易网络　 /　 六阶段研究报告</div>
<div class="headline">进口国补购粮食，<br>何时会加重全球食品短缺？</div>
<p class="deck">同一批玉米改运给德国和冰岛，两国的禽肉缺口缩小了。把其他市场少收到的货也算进去，全球却多缺了约 102 吨禽肉。</p>
<figure aria-label="两国与其他市场的禽肉供应缺口变化，全球为二者之和">
<figcaption>波兰玉米交付受阻后，禽肉缺口怎样改变<span>分散采购均衡相对首批不补购　·　十批合计，吨</span></figcaption>
<div class="flow"><span>德国和冰岛</span><div><i style="width:74%"></i></div><b>−289.24</b></div>
<div class="flow harm"><span>其他市场</span><div><i style="width:100%"></i></div><b>+390.86</b></div>
<div class="flow harm total"><span>全球合计</span><div><i style="width:26%"></i></div><b>+101.62</b></div>
<span class="hint">2013 年贸易图上的条件模拟。案例按结果选择，未观测到各国实际采取这些订单。</span>
</figure>
<a class="btn" href="explorer.html">交互查看 742 个情景 ↗</a>
<a href="#evidence">阅读网络检验</a>　<a href="#theory">查看推导</a></header>"""
JS = """const sections=[...document.querySelectorAll('section[id]')], links=[...document.querySelectorAll('nav a')];
function mark(){let current=0;sections.forEach((s,i)=>{if(s.getBoundingClientRect().top<=130)current=i});
links.forEach((a,i)=>a.classList.toggle("current",i===current));document.getElementById("track").style.width=(100*scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight))+"%"}
addEventListener('scroll',mark,{passive:true});mark();"""
NODE = """const k=require(process.argv[1]),fs=require('fs'),data=JSON.parse(fs.readFileSync(0,'utf8'));
const output=data.map(([formula,displayMode])=>{try{return k.renderToString(formula,{displayMode,throwOnError:true,strict:"ignore",output:"htmlAndMathml"})}
catch(e){console.error(formula,e.message);process.exitCode=1;return ""}});
process.stdout.write(JSON.stringify(output));"""


def math_css():
    css=(KATEX/'katex.min.css').read_text(encoding='utf8')
    def embed(m):
        data=base64.b64encode((KATEX/m[1]).read_bytes()).decode()
        return 'src:url(data:font/woff2;base64,'+data+') format("woff2")'
    css,n=re.subn(r'src:url\((fonts/[^)]+\.woff2)\)[^}]+',embed,css)
    assert n>10 and 'url(fonts' not in css
    return css


def render(chapters):
    eq=[]
    def formula(src, opt):
        eq.append((src.strip(), bool(opt["display_mode"])))
        return f"EQMATHMARK{len(eq)-1}STOP"
    md=MarkdownIt('commonmark',{'html':False}).enable('table')
    md.use(dollarmath_plugin,renderer=formula,allow_labels=False)
    aliases={name:'#'+c for c,n,title,name in chapters}
    aliases['index.html']='#top'
    nav='';body=''
    for c,num,title,name in chapters:
        raw=(OUT/name).read_text(encoding="utf8")
        markup=md.render(raw)
        doc=BeautifulSoup(markup,'html.parser')
        for link in doc.select('a[href]'):
            key=unquote(link['href'])
            if key in aliases: link['href']=aliases[key]
            elif key.startswith(('https://','http://')): link['rel']='noreferrer'
            else:
                local=OUT/key.split('#')[0]
                if not local.exists(): raise FileNotFoundError(f"{name}: {local}")
        for table in doc.find_all("table"):
            table.wrap(doc.new_tag('div',attrs={'class':'scroll','tabindex':'0'}))
        subs=[]
        for i,h in enumerate(doc.find_all("h2")):
            h['id']=f'{c}-{i}'
            subs.append(f'<a href="#{c}-{i}">{h.get_text()}</a>')
        nav+=f'<a href="#{c}"><span>{num}</span>{title}</a>'
        head=f'<div class="chapter">{num}　/　{title}<a href="{name}">Markdown 原稿 ↗</a></div>'
        if len(subs)>=3:
            doc.h1.insert_after(BeautifulSoup('<div class="submenu">'+''.join(subs)+'</div>',"html.parser"))
        if "$" in doc.get_text():
            for t in doc.get_text().splitlines():
                if "$" in t: raise ValueError(f'Unrendered math in {name}: {t[:280]}')
        body+=f'<section id="{c}">'+head+str(doc)+'</section>'
    formulas=list(dict.fromkeys(eq))
    proc=subprocess.run(['node','-e',NODE,str(KATEX/'katex.min.js')],input=json.dumps(formulas),
                        encoding='utf8',capture_output=True)
    if proc.returncode:raise RuntimeError(proc.stderr[:3400])
    output=dict(zip(formulas,json.loads(proc.stdout)))
    body=re.sub(r'EQMATHMARK(\d+)STOP',lambda m:output[eq[int(m[1])]],body)
    license=(KATEX/'LICENSE').read_text(encoding='utf8')
    html=f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>进口国保供与全球短缺 · 粮食供应链研究</title>
<!-- KaTeX license
{license}
--><style>{math_css()}{CSS}</style></head><body><div id="track"></div>
<aside><strong>粮食供应链<br>鲁棒性研究</strong><small>2013 年生产贸易网络<br>2014–2024 年事件</small><nav>{nav}</nav>
<a class="jump" href="explorer.html">查看情景与均衡 ↗</a><a class="jump" href="#top">返回开头 ↑</a></aside>
<main id="top"><div class="body">{COVER}{body}</div></main><script>{JS}</script></body></html>"""
    assert 'EQMATHMARK' not in html and 'katex-error' not in html
    assert not set(re.findall(r'href="#([^"]+)"',html)) - set(re.findall(r'id="([^"]+)"',html))
    print('Rendered',len(chapters),'chapters,',len(eq),'formulae,',body.count('<table>'),'tables')
    return html


if __name__=='__main__':
    (OUT/'index.html').write_text(render(CHAPTERS),encoding="utf8")


'use strict';
// A bilateral key preserves direction. Its value is a list of product-specific records.
const partnerKey=(a,b)=>192*a+b;
const byPair=new Map(), byProduct=Array.from({length:125},()=>[]);
const isTrade=()=>state.mode==='trade';
const mapState=(k=106,a=-1,d='both',pair=-1,limit=20)=>({mode:'trade',k,a,d:a<0?'both':d,pair,limit,page:0});
let market, countryIds;
function initTrade(countries){
  const partners=new Set();
  for(let e=0;e<M.counts[0];e++){
    const a=area(src[e]),b=area(dst[e]), key=partnerKey(a,b);
    partners.add(a);partners.add(b);
    if(!byPair.has(key))byPair.set(key,[]);
    byPair.get(key).push(e);
    byProduct[typ(src[e])].push(e);
  }
  if(byPair.size!==32863)throw Error('贸易方向索引不一致');
  for(const arr of byProduct)arr.sort((e,f)=>flow[f]-flow[e]);
  countryIds=countries.filter(a=>partners.has(a));
  $('tradeCountry').innerHTML=option(-1,'全球 · 所有地区')+countryIds.map(a=>option(a,areaNames[a]+' · '+M.codes[a])).join('');
  const items=byProduct.map((_,k)=>k).sort((a,b)=>M.names[a].localeCompare(M.names[b],'zh'));
  $('tradeProduct').innerHTML=option(-1,'全部产品 · 按种类数')+items.map(k=>option(k,M.names[k]+(byProduct[k].length?'':'（无贸易）'))).join('');
  $('tradeProduct').onchange=e=>openTrade(+e.target.value,state.a,state.d);
  $('tradeCountry').onchange=e=>openTrade(state.k,+e.target.value,state.d);
  $('tradeDirection').onchange=e=>openTrade(state.k,state.a,e.target.value);
  $('tradeLimit').onchange=e=>openTrade(state.k,state.a,state.d,state.pair,+e.target.value);
  $('trade').onclick=()=>{
    if(isTrade()){openTrade();return}
    if(state.mode==='country')openTrade(-1,state.a);
    else if(focus>=0&&focus<N&&!generic())openTrade(typ(focus),area(focus));
    else openTrade();
  };
}
function openTrade(k=106,a=-1,d='both',pair=-1,limit=20){
  if(!live.length)return;
  if(sim)stopLab();
  navigate(mapState(k,a,d,pair,limit));
}
function tradeUI(){
  const show=isTrade();
  for(const key of ['tradeProduct','tradeCountry','tradeDirection','tradeLimit','tradeQuick'])$(key).hidden=!show;
  for(const key of ['country','group','productionQuick'])$(key).hidden=show;
  document.body.classList.toggle('trading',show);
  $('trade').classList.toggle('active',show&&!sim);
  $('explore').classList.toggle('active',!show&&!sim);
  $('q').placeholder=show?'搜索产品或地区，例如 大豆、中国大豆、乌克兰玉米':'搜索国家、产品或工序，例如 中国大豆、乌克兰玉米、家禽养殖';
  $('home').textContent=show?'全球视图':'返回全图';
  $('hint').textContent=show?'点击国家筛选贸易伙伴 · 点选线路查看双向数据 · 滚轮缩放':'拖动平移与调整节点 · 滚轮缩放 · 点击节点或连线查看详情';
}
function shareDisplay(n,d,complete){
  if(complete)return '100%';
  const ratio=n/d;
  return ratio>=.99995?'超过 99.99%':pct(ratio);
}
function layoutTrade(){
  const {k,a,d,limit,pair}=state;
  const routes=[],incoming=new Float64Array(192),outgoing=new Float64Array(192);
  function record(u,v,value,e){
    outgoing[u]+=value;incoming[v]+=value;
    if(a>=0&&!((u===a&&d!=='in')||(v===a&&d!=='out')))return;
    routes.push({u,v,value,e,key:partnerKey(u,v)});
  }
  if(k<0){
    byPair.forEach((es,key)=>record(Math.floor(key/192),key%192,es.length,-1));
    routes.sort((p,q)=>q.value-p.value||p.key-q.key);
  }else for(const e of byProduct[k])record(area(src[e]),area(dst[e]),flow[e],e);
  const selected=routes.find(r=>r.key===pair);
  const shown=routes.slice(0,limit||routes.length);
  if(selected&&!shown.includes(selected))shown.push(selected);
  const sum=arr=>arr.reduce((v,r)=>v+r.value,0);
  const regions=new Set(),vis=new Set();
  routes.forEach(r=>{regions.add(r.u);regions.add(r.v)});
  shown.forEach(r=>{vis.add(r.u);vis.add(r.v)});
  if(a>=0)vis.add(a);
  for(const n of vis){
    const [x,y]=M.xy[n]||[146,520];
    add(n,x,y);
  }
  market={routes,shown,regions,incoming,outgoing,selected,allSum:sum(routes),shownSum:sum(shown)};
  bounds=[-8,0,1096,550];
  $('tradeCountry').value=a;$('tradeProduct').value=k;$('tradeDirection').value=d;
  $('tradeDirection').disabled=a<0;$('tradeLimit').value=limit;
  $('title').textContent=(a<0?'全球':areaNames[a])+' · '+(k<0?'全部产品':M.names[k])+({in:'进口',out:'出口',both:'贸易'})[d];
  $('counts').textContent='显示 '+fmt(shown.length)+' / '+fmt(routes.length)+' 条';
  $('home').disabled=a<0&&!selected&&limit===20;
  $('legend').innerHTML='<span><i style="--c:#197b6c"></i>'+(k<0?'出口品类记录较多':'净出口地')+'</span><span><i style="--c:#c76835"></i>'+(k<0?'进口品类记录较多':'净进口地')+'</span><span><b style="color:#2268a1">⟶</b> 出口地 → 进口地</span><span>线宽随'+(k<0?'产品种类数':'首轮贸易量')+'增加</span><span id="coverage">'+(routes.length?'覆盖 '+shareDisplay(market.shownSum,market.allSum,shown.length===routes.length)+(k<0?' 的产品记录':' 的流量'):'无对应记录')+'</span>';
}
const tradeValue=r=>state.k<0?r.value+' 种':qty(state.k,r.value);
const routeTitle=r=>areaNames[r.u]+' → '+areaNames[r.v];
const regionColor=a=>market.incoming[a]===market.outgoing[a]?"#758884":market.incoming[a]>market.outgoing[a]?'#c76835':'#197b6c';
function tradeTip(el){
  if(el.dataset.i!=null){
    const a=+el.dataset.i;
    const value=n=>state.k<0?fmt(n)+' 条':qty(state.k,n);
    return areaNames[a]+' · 全球进口 '+value(market.incoming[a])+' · 出口 '+value(market.outgoing[a]);
  }
  const r=market.shown[+el.dataset.l];
  return routeTitle(r)+' · '+tradeValue(r)+(state.k<0?'':' · 占目的地进口 '+pct(r.value/market.incoming[r.v]));
}
function drawTrade(){
  const {routes,shown,selected,incoming,outgoing}=market;
  const {k,a}=state;
  const top=routes[0]?.value||1, weight=n=>incoming[n]+outgoing[n];
  const peak=Math.max(...Array.from(positions.keys(),weight),1e-50);
  const nodes=[...positions.keys()].sort((u,v)=>weight(v)-weight(u));
  const order=[...new Set([...(selected?[selected.u,selected.v]:[]),...(a>=0?[a]:[]),...nodes])];
  const rad=n=>n===a?12:4.1+7.5*Math.sqrt(weight(n)/peak);
  let map='<rect x="0" y="0" width="1080" height="550" fill="#f5f9f6"/>';
  for(let x=90;x<1080;x+=90)map+='<path d="M'+x+' 25v485" stroke="#e1ebe5" stroke-dasharray="3 6"/>';
  for(let j=-60;j<=60;j+=30)map+='<path d="M0 '+(28+(86-j)*3.35)+'h1080" stroke="#e1ebe5" stroke-dasharray="3 6"/>';
  map+='<path d="'+M.land+'" fill="#dbe7df" fill-rule="evenodd" stroke="#c6d9ce" stroke-width=".8" pointer-events="none"/>';
  const landText=(x,y,s,sz,color,anchor='middle')=>'<text x="'+x+'" y="'+y+'" fill="'+color+'" font-size="'+sz+'" text-anchor="'+anchor+'" font-weight="600" stroke="#f7faf6" stroke-width="4" paint-order="stroke" stroke-linejoin="round">'+s+'</text>';
  const labelRects=[];
  let paths='',labels='',marks='',tail='';
  const crop=n=>Math.round(n*10)/10;
  // Keep every route on the full map. Group weak lines into one SVG path when there are thousands.
  for(let j=shown.length-1;j>=0;j--){
    const r=shown[j],p=positions.get(r.u),q=positions.get(r.v);
    const dx=q.x-p.x,dy=q.y-p.y,len=Math.hypot(dx,dy)||.1;
    const bend=Math.min(144,Math.max(11,len*(.23+.03*(r.u%5))));
    const mx=crop((p.x+q.x)/2+dy*bend/len),my=crop(Math.max(2,Math.min(542,(p.y+q.y)/2-dx*bend/len)));
    const path='M'+p.x+','+p.y+' Q'+mx+','+my+' '+q.x+','+q.y;
    if(j>=260&&r!==selected){tail+=path;continue}
    const active=r===selected, color=active?'#9c3c1b':a>=0&&r.u===a?'#147767':'#256eab';
    const width=crop(.9+6.9*Math.sqrt(r.value/top));
    const opacity=active?.96:selected?.13:j<6?.78:j<20?.55:j<60?.32:.16;
    const t=.57+.06*(r.u%3),x=(1-t)**2*p.x+2*(1-t)*t*mx+t*t*q.x,y=(1-t)**2*p.y+2*(1-t)*t*my+t*t*q.y;
    const rot=Math.atan2((1-t)*(my-p.y)+t*(q.y-my),(1-t)*(mx-p.x)+t*(q.x-mx))*180/Math.PI;
    const s=.8+width*.081;
    paths+='<g data-l="'+j+'" data-pair="'+r.key+'" opacity="'+opacity+'" cursor="pointer"><path d="'+path+'" fill="none" stroke="transparent" stroke-width="'+(width+9)+'"/><path d="'+path+'" fill="none" stroke="'+color+'" stroke-width="'+width+'"/>'+
      '<path d="M-6 -6L8 0L-6 6Z" transform="translate('+crop(x)+' '+crop(y)+')rotate('+crop(rot)+')scale('+s+')" fill="'+color+'" stroke="#fafdf9" stroke-width="1.2"/></g>';
  }
  if(tail)map+='<path d="'+tail+'" fill="none" stroke="#497d9b" stroke-width=".48" opacity=".16" pointer-events="none"/>';
  for(const n of order){
    const {x,y}=positions.get(n),r=rad(n),on=selected&&(selected.u===n||selected.v===n);
    const ink=regionColor(n),alpha=selected&&!on?.32:1;
    marks='<g cursor="pointer" data-i="'+n+'" transform="translate('+x+','+y+')" opacity="'+alpha+'">'+(n===a||on?circle(r+4,'#ffffff','#1c453e',1.7):'')+circle(r,ink,'#fff',1.65)+circle(r*.29,'white')+'</g>'+marks;
    if(labelRects.length>=16&&!on||selected&&!on&&n!==a)continue;
    const label=areaNames[n],w=label.length*15+7,h=20;
    const choices=[[0,-r-16],[0,r+17],[r+w/2+5,0],[-r-w/2-5,0],[r+w/2+4,-r-7],[-r-w/2-4,r+9],[r+w/2+4,r+12],[-r-w/2-4,-r-10]];
    for(const [ox,oy] of choices){
      const cx=x+ox,cy=y+oy;
      if(cx<w/2||cx>1080-w/2||cy<10||cy>539)continue;
      if(labelRects.some(b=>Math.abs(cx-b.x)<(b.w+w)/2+3&&Math.abs(cy-b.y)<h+2))continue;
      if(nodes.some(m=>m!==n&&Math.abs(cx-positions.get(m).x)<w/2+rad(m)&&Math.abs(cy-positions.get(m).y)<h/2+rad(m)))continue;
      labelRects.push({x:cx,y:cy,w});labels+='<g cursor="pointer" data-i="'+n+'">'+landText(cx,cy+5,label,15,'#173f39')+'</g>';break;
    }
  }
  if(!routes.length)labels+='<rect x="280" y="228" width="520" height="76" rx="12" fill="white" opacity=".95"/>'+landText(540,272,'这个范围没有正流量贸易记录，请切换产品或地区',17,'#25463c');
  if(selected){
    const caption=routeTitle(selected)+'   ·   '+tradeValue(selected);
    labels+='<g pointer-events="none">'+landText(540,525,caption,18,'#934127')+'</g>';
  }
  $('world').innerHTML=map+paths+marks+labels;
}

function tradeDetails(r){
  const {u,v,key,e}=r;
  const reverse=partnerKey(v,u), rev=byPair.get(reverse)||[],items=byPair.get(key);
  const back=state.k<0?rev.length:rev.find(i=>typ(src[i])===state.k);
  const hasReverse=state.k<0?back>0:back!==undefined;
  const reverseQty=state.k<0?back+' 种':hasReverse?qty(state.k,flow[back]):'无记录';
  const head='<div class="spread"><small>双边贸易 · '+(state.k<0?'全部产品':M.names[state.k])+'</small>'+button('返回列表 ×','tradeClear','link')+'</div><h2>'+routeTitle(r)+'</h2>'+
    grid([['正向',tradeValue(r)],['反向',reverseQty]])+
    (hasReverse?button('对调方向　⇄','reverse','link'):'');
  const topology=button('在供应链全景中展开 →','s-pair:'+key+':'+e,'block primary');
  if(state.k<0){
    const ordered=items.slice().sort((a,b)=>params[b]-params[a]);
    return head+topology+'<h3>出口产品 · '+items.length+' 种</h3><small>按各产品出口至该地的份额排序</small>'+ordered.map(i=>row(name(src[i]),'good:'+typ(src[i]),qty(src[i],flow[i]),pct(params[i]))).join('');
  }
  return head+topology+'<h3>两地的贸易份额</h3>'+
    [[areaNames[u]+'出口至'+areaNames[v]+'的比例',params[e]],
     [areaNames[v]+'进口自'+areaNames[u]+'的比例',flow[e]/imports[dst[e]]]].map(([label,share])=>'<div class="meter"><div class="spread"><span>'+label+'</span><b>'+pct(share)+'</b></div><div><i style="width:'+Math.min(100,100*share)+'%"></i></div></div>').join('')+
    '<div class="tabs">'+button('看出口去向','originList:'+u)+button('看进口来源','destList:'+v)+'</div>'+
    button('这两地还交易了哪些产品？','pairList','block')+
    '<h3>接着追踪国内生产</h3>'+[src[e],dst[e]].map(i=>row(title(i),'node:'+i,id(i),'上下游')).join('')+
    '<p>数值取自模型首轮。原始贸易矩阵按出口地分配，进口份额另用目的地的所有来源计算。</p>';
}
function inspectTrade(){
  const {k,a,d,page}=state,{routes,selected,incoming,outgoing,regions}=market;
  let h='';
  if(selected)h=tradeDetails(selected);
  else{
    const goods=k<0?'全部产品':M.names[k],metric=n=>k<0?fmt(n)+' 条':qty(k,n);
    h='<div class="kicker">2013　/　'+(k<0?'跨产品统计':'模型首轮贸易量')+'</div><h2>'+(a<0?'全球':areaNames[a])+' · '+goods+'</h2>';
    h+=a<0?grid([[k<0?'贸易记录':'贸易总量',metric(market.allSum)],['有贸易的地区',regions.size]]):
      grid([[k<0?'进口记录':'进口总量',metric(incoming[a])],[k<0?'出口记录':'出口总量',metric(outgoing[a])]]);
    if(k<0)h+='<p>一条记录对应一种产品和一个方向。线宽按产品种类数计算，包含极小流量。</p>';
    if(k>=0&&a>=0){
      const i=idx(a,k);
      h+='<div class="pair">'+(ins[i].length||outs[i].length?button('展开上下游','node:'+i):'')+(produces[i]?button('模拟减产','shock:'+i):'')+'</div>';
    }
    if(a>=0&&routes.length){
      const byPartner=routes.slice().sort((r,s)=>areaNames[r.u===a?r.v:r.u].localeCompare(areaNames[s.u===a?s.v:s.u],'zh'));
      h+='<select id="pickRoute" class="block" aria-label="直接选择贸易伙伴">'+option(-1,'直接查找贸易伙伴 · '+(regions.size-1)+' 个地区')+byPartner.map(r=>option(r.key,areaNames[r.u===a?r.v:r.u]+' · '+(r.u===a?'出口至':'进口自')+' · '+tradeValue(r))).join('')+'</select>';
    }
    const listTitle=d==='in'?'进口来源':d==='out'?'出口去向':'贸易流向';
    h+='<div class="spread"><h3>'+listTitle+' · '+fmt(routes.length)+'</h3>'+button('导出明细 ↓','tradeCsv','link')+'</div>';
    if(routes.length){
      const per=10,pages=Math.ceil(routes.length/per);
      h+='<small>按'+(k<0?'产品种类数':'实物量')+'排序 · 点选查看双边详情</small>';
      const pager='<div class="spread paging">'+button('上一页','tpage:'+(page-1))+'<label><input id="tpage" aria-label="贸易列表页码" type="number" min="1" max="'+pages+'" value="'+(page+1)+'"> / '+pages+'</label>'+button('下一页','tpage:'+(page+1))+'</div>';
      if(pages>1)h+=pager;
      h+=routes.slice(page*per,page*per+per).map(r=>{
        const share=a>=0&&d!=='both'&&k>=0?pct(r.value/(d==='in'?incoming[a]:outgoing[a])):'';
        return '<button class="tradeRow" data-do="route:'+r.key+'"><span>'+routeTitle(r)+'</span><b>'+tradeValue(r)+'</b><i style="width:'+Math.max(.1,r.value/routes[0].value*100)+'%"></i>'+(share?'<small>占'+(d==='in'?'进口':'出口')+' '+share+'</small>':'')+'</button>';
      }).join('');
    }else h+='<p>没有这个方向的贸易数据。可以换个产品，或者回到全球视图。</p>';
  }
  $('panel').innerHTML=h;
  if($('pickRoute'))$('pickRoute').onchange=e=>{if(+e.target.value>=0)tradeAction('route',+e.target.value)};
  if($('tpage')){
    const p=$('tpage');p.onchange=()=>tradeAction('tpage',+p.value-1);
    p.closest('.paging').firstChild.disabled=page===0;
    p.closest('.paging').lastChild.disabled=page+1===+p.max;
  }
  $('panel').parentNode.scrollTop=0;
}
function tradeAction(key,i){
  const {k,a,d,limit,pair}=state;
  if(key==='example'){
    const br=M.codes.indexOf('BRA'),cn=M.codes.indexOf('CHN'),uk=M.codes.indexOf('UKR');
    [()=>openTrade(106,cn,'in'),()=>openTrade(51,uk,'out'),()=>openTrade(121),()=>openTrade(-1,br,'out',partnerKey(br,cn))][i]();
  }else if(key==='tradeNode')openTrade(typ(i),area(i));
  else if(key==='tradeArea')openTrade(isTrade()?k:-1,i);
  else if(key==='tradeProduct')openTrade(i,isTrade()?a:-1,isTrade()?d:'both');
  else if(key==='country'&&isTrade())openTrade(k,i);
  else if(key==='tradeClear')openTrade(k,a,d,-1,limit);
  else if(key==='route')openTrade(k,a,d,i,limit);
  else if(key==='originList')openTrade(k,i,'out');
  else if(key==='destList')openTrade(k,i,'in');
  else if(key==='reverse')openTrade(k,a,d==='in'?'out':d==='out'?'in':'both',partnerKey(pair%192,Math.floor(pair/192)),limit);
  else if(key==='pairList')openTrade(-1,a,d,pair,limit);
  else if(key==='good')openTrade(i,a,d,pair,limit);
  else if(key==='tpage'){
    state.page=Math.max(0,Math.min(Math.floor((market.routes.length-1)/10),Math.floor(i)));inspectTrade();
  }else if(key==='tradeCsv'){
    const data=['出口地,进口地,产品,首轮贸易量,单位,占来源地该产品出口比例,占目的地该产品进口比例'];
    for(const r of market.routes)for(const e of r.e<0?byPair.get(r.key):[r.e]){
      data.push([an(src[e]),an(dst[e]),name(src[e]),flow[e],qty(src[e],1).slice(1),params[e],flow[e]/imports[dst[e]]].join(','));
    }
    download('FABIO-2013-trade.csv','\ufeff'+data.join('\r\n'),'text/csv;charset=utf-8');
  }else return false;
  return true;
}
function selectTrade(d){
  if(d.i!=null)openTrade(state.k,+d.i,'both',-1,state.limit);
  else if(d.l!=null)tradeAction('route',market.shown[+d.l].key);
  if(innerWidth<=820&&!document.body.classList.contains('wide')&&d.l!=null)$('panel').scrollIntoView({behavior:'smooth'});
}


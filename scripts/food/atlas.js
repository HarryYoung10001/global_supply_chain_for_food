'use strict';
const $=id=>document.getElementById(id), N=24000, size=46656;
const areaNames='阿富汗 阿尔巴尼亚 阿尔及利亚 安哥拉 安提瓜和巴布达 阿根廷 亚美尼亚 澳大利亚 奥地利 阿塞拜疆 巴哈马 巴林 孟加拉国 巴巴多斯 白俄罗斯 比利时 比利时与卢森堡 伯利兹 贝宁 玻利维亚 波黑 博茨瓦纳 巴西 文莱 保加利亚 布基纳法索 布隆迪 佛得角 柬埔寨 喀麦隆 加拿大 中非 乍得 智利 中国香港 中国澳门 中国台湾 中国大陆 哥伦比亚 刚果（布） 哥斯达黎加 克罗地亚 古巴 塞浦路斯 捷克 捷克斯洛伐克 科特迪瓦 朝鲜 刚果（金） 丹麦 吉布提 多米尼克 多米尼加 厄瓜多尔 埃及 萨尔瓦多 厄立特里亚 爱沙尼亚 斯威士兰 埃塞俄比亚 斐济 芬兰 法国 法属波利尼西亚 加蓬 冈比亚 格鲁吉亚 德国 加纳 希腊 格林纳达 危地马拉 几内亚 几内亚比绍 圭亚那 海地 洪都拉斯 匈牙利 冰岛 印度 印度尼西亚 伊朗 伊拉克 爱尔兰 以色列 意大利 牙买加 日本 约旦 哈萨克斯坦 肯尼亚 基里巴斯 科威特 吉尔吉斯斯坦 老挝 拉脱维亚 黎巴嫩 莱索托 利比里亚 利比亚 立陶宛 卢森堡 马达加斯加 马拉维 马来西亚 马尔代夫 马里 马耳他 毛里塔尼亚 毛里求斯 墨西哥 蒙古 黑山 摩洛哥 莫桑比克 缅甸 纳米比亚 尼泊尔 荷兰 荷属安的列斯 新喀里多尼亚 新西兰 尼加拉瓜 尼日尔 尼日利亚 北马其顿 挪威 阿曼 巴基斯坦 巴拿马 巴布亚新几内亚 巴拉圭 秘鲁 菲律宾 波兰 葡萄牙 波多黎各 卡塔尔 韩国 摩尔多瓦 世界其他地区 罗马尼亚 俄罗斯 卢旺达 圣基茨和尼维斯 圣卢西亚 圣文森特和格林纳丁斯 萨摩亚 圣多美和普林西比 沙特阿拉伯 塞内加尔 塞尔维亚 塞尔维亚和黑山 塞拉利昂 新加坡 斯洛伐克 斯洛文尼亚 所罗门群岛 索马里 南非 南苏丹 西班牙 斯里兰卡 苏丹 苏里南 瑞典 瑞士 叙利亚 塔吉克斯坦 泰国 东帝汶 多哥 特立尼达和多巴哥 突尼斯 土耳其 土库曼斯坦 苏联 乌干达 乌克兰 阿联酋 英国 坦桑尼亚 美国 乌拉圭 乌兹别克斯坦 瓦努阿图 委内瑞拉 越南 也门 南斯拉夫 赞比亚 津巴布韦'.split(' ');
const groups=['谷物与豆薯','油料与坚果','果蔬与香料','糖类与饮品','油脂与油粕','纤维与工业原料','畜禽与饲草','肉类与屠宰','乳蛋与水产'];
const colors=['#c68023','#459265','#ac5150','#9071b2','#328b8d','#627fae','#b96532','#ca536b','#438db3'];
const edgeNames=['国际贸易','生产投入','转换产出','外生产出'], strokes=['#3d7eb3','#c88736','#238670','#8261ab'];
const idx=(a,k)=>k<125?a*125+k:N+a*118+k-125, typ=i=>i<N?i%125:(i-N)%118+125, area=i=>i<N?Math.floor(i/125):Math.floor((i-N)/118);
const id=i=>i<N?'I'+(i+1):'P'+(i-N+1),an=i=>areaNames[area(i)],name=i=>M.names[typ(i)],title=i=>an(i)+' · '+name(i);
const nodes=Array.from({length:size},(_,i)=>i), lists=Array.from({length:243},()=>[]), ins=nodes.map(()=>[]), outs=nodes.map(()=>[]);
const total=M.counts.reduce((a,b)=>a+b), src=new Uint16Array(total),dst=new Uint16Array(total),kind=new Uint8Array(total),params=new Float64Array(total),flow=new Float64Array(total);
const food=new Float64Array(size),produces=new Uint8Array(N), imports=new Float64Array(N), fam=M.family, agg=new Map(), live=[];
const fmt=v=>v.toLocaleString('en-US',{maximumFractionDigits:2}),pct=v=>v>0&&v<.0001?'<0.01%':fmt(v*100)+'%',sig=v=>v>0&&v<.001?v.toExponential(2):String(+v.toPrecision(6));
function val(v){return v>=1e8?fmt(v/1e8)+' 亿':v>=1e4?fmt(v/1e4)+' 万':v>0&&v<.01?v.toExponential(2):fmt(v)}
const isAnimal=i=>[3,11,13,14,16,35,46,57,77,82,85,91,99].includes(typ(i));
function qty(i,v){return val(v)+(isAnimal(i)?'头 / 只':'吨')}
const button=(text,act,cls='')=>'<button class="'+cls+'" data-do="'+act+'">'+text+'</button>';
const row=(text,act,detail='',right='',color='')=>button((color?'<i class="dot" style="--c:'+color+'"></i>':'')+'<span>'+text+(detail?'<small>'+detail+'</small>':'')+'</span><em>'+right+'　›</em>',act,'row');
const option=(i,s)=>'<option value="'+i+'">'+s+'</option>';
const grid=entries=>'<div class="grid">'+entries.map(([a,b])=>'<div><small>'+a+'</small><b>'+b+'</b></div>').join('')+'</div>';
let X,S,E,D,historyStack=[],state=Supply.initial(),focus=-1,base,sim=null,zoom=1,tx=0,ty=0,positions,lines,boxes,bounds,selectedEdge=-1;
async function boot(){
  const raw=Uint8Array.from(atob($('payload').textContent.trim()),s=>s.charCodeAt(0));
  $('payload').remove();
  const buffer=await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  let offset=0;
  function take(n,T=Float64Array){const a=new T(buffer.slice(offset,offset+n*T.BYTES_PER_ELEMENT));offset+=a.byteLength;return a}
  [X,S,E,D]=[0,1,2,3].map(()=>take(N));
  let o=0;
  M.counts.forEach((n,k)=>{
    const a=take(n,Uint16Array),b=take(n,Uint16Array),v=take(n);
    for(let j=0;j<n;j++,o++){
      const u=src[o]=a[j]+(k>=2?N:0),w=dst[o]=b[j]+(k===1?N:0);
      params[o]=v[j];kind[o]=k;outs[u].push(o);ins[w].push(o);
      flow[o]=v[j]*(k===0?X[u]*E[u]:k===1?X[u]*D[u]:k===2?food[u]:1);
      if(k===0)imports[w]+=flow[o];else{
        if(k===1)food[w]+=flow[o];else produces[w]=1;
        const key=typ(u)*243+typ(w);
        if(!agg.has(key))agg.set(key,[]);
        agg.get(key).push(o);
      }
    }
  });
  for(const i of nodes)if(ins[i].length+outs[i].length){
    live.push(i);lists[typ(i)].push(i);
    for(const ar of [ins[i],outs[i]])ar.sort((a,b)=>flow[b]-flow[a]);
  }
  lists.forEach(ar=>ar.sort((a,b)=>(b<N?X[b]:ins[b].length)-(a<N?X[a]:ins[a].length)));
  if(live.length!==27609||offset!==buffer.byteLength||areaNames.length!==192)throw Error('数据索引校验失败');
  const countries=areaNames.map((n,a)=>a).filter(a=>live.some(i=>area(i)===a)).sort((a,b)=>areaNames[a].localeCompare(areaNames[b],'zh'));
  const opts=countries.map(a=>option(a,areaNames[a]+' · '+M.codes[a])).join('');
  $('country').innerHTML=option(-1,'全部国家和地区')+opts;$('origin').innerHTML=countries.filter(a=>produces.subarray(a*125,a*125+125).some(Boolean)).map(a=>option(a,areaNames[a]+' · '+M.codes[a])).join('');
  $('group').innerHTML=option(-1,'全部产品与工序')+groups.map((n,g)=>option(g,n)).join('');
  $('origin').value=M.codes.indexOf('UKR');cropOptions(51);
  initTrade(countries);
  Supply.init();
  Net.init(countries);
  $('loading').hidden=true;
  if(location.hash==='#network')state=Net.initial();
  render();document.body.dataset.ready='yes';
}
function pageRows(ar,f,p=0,key='more'){
  return (p>0?button('← 上一页',key+':'+Math.max(0,p-10),'block'):'')+ar.slice(p,p+10).map(f).join('')+(ar.length>p+10?button('查看更多 · 还有 '+(ar.length-p-10)+' 项',key+':'+(p+10),'block'):'');
}
function tip(e,text){
  const t=$('tip'),r=$('viewport').getBoundingClientRect();
  t.textContent=text;t.hidden=false;
  t.style.left=Math.max(3,Math.min(r.width-t.offsetWidth-6,e.clientX-r.left+15))+'px';
  t.style.top=Math.max(3,Math.min(r.height-t.offsetHeight-6,e.clientY-r.top+14))+'px';
}
function navigate(next){
  if(state.mode==='panorama')Supply.remember();
  historyStack.push({...state,focus,selectedEdge,view:[zoom,tx,ty]});
  if(historyStack.length>50)historyStack.shift();
  state=next;selectedEdge=-1;focus=next.focus??next.i??-1;
  $('hits').hidden=true;$('hits').innerHTML='';render();
}
function back(){
  if(!historyStack.length)return;
  if(sim&&['trade','panorama','supply','network'].includes(historyStack[historyStack.length-1].mode))stopLab();
  state=historyStack.pop();focus=state.focus;selectedEdge=state.selectedEdge;render();
  [zoom,tx,ty]=state.view;transform();
}
function nodeView(i){navigate({mode:'node',i,limit:6})}
function layer(k){if(k<125&&!sim){openTrade(k);return}navigate({mode:'layer',k})}
function region(i){
  const r=M.regions[area(i)]||'';
  return r.startsWith('Asia')?0:r.startsWith('Europe')?1:r.startsWith('Africa')?2:r.startsWith('America')?3:4
}
const continents=['亚洲','欧洲','非洲','美洲','大洋洲及其他'], palette=['#c06c35','#567fb4','#9b7930','#339174','#976ab2'];
const presets=[
  {title:'大豆 · 压榨与养猪',origin:'BRA',item:106,recv:'CHN',end:76,desc:'多国大豆汇入中国的可用量。压榨同时产生豆油和豆粕，豆粕又是养猪的投入之一。'},
  {title:'玉米 · 饲料与禽肉',origin:'UKR',item:51,recv:'PRT',end:83,desc:'乌克兰玉米经贸易进入葡萄牙，可作为家禽饲料，影响当地禽肉供给。'},
  {title:'葵花籽 · 榨油与出口',origin:'UKR',item:112,recv:'IND',end:114,desc:'葵花籽在乌克兰压榨成油和油粕。成品油通过国际贸易运往印度等国。'}
];
function trail(p){
  const c=presets[p],a=M.codes.indexOf(c.origin),b=M.codes.indexOf(c.recv);
  navigate({mode:'case',p,focus:idx(b,p===2?114:c.item),a,b});
}
function createTrail(){
  const {p,a,b}=state;
  const place=(c,k,x,y)=>add(idx(c,k),x,y);
  const path=(...seq)=>seq.slice(1).forEach((v,j)=>{const e=outs[seq[j]].find(e=>dst[e]===v);if(e!==undefined)line(e)});
  const inputs=(v,n,xx,yy,dy,filter,ex=[])=>{
    const arr=ins[v].filter(e=>filter(e)&&!ex.includes(src[e])).slice(0,n);
    arr.forEach((e,j)=>{add(src[e],xx,yy+j*dy);line(e)});
  };
  const k=presets[p].item;
  if(p===0){
    const soy=place(b,106,277,285),mill=place(b,225,469,191),meal=place(b,104,638,241),pig=place(b,196,800,337);
    inputs(soy,5,75,46,123,e=>kind[e]===0);
    path(soy,mill,meal,pig);path(mill,place(b,105,642,65));path(soy,pig);
    path(place(b,51,570,390),pig);path(place(b,121,570,515),pig);
    path(pig,place(b,77,982,370),place(b,197,982,512),place(b,76,796,512));
    const hen=place(b,202,829,121);
    path(meal,hen,place(b,82,991,122));
  }else if(p===1){
    const maize=place(b,k,282,255),farm=place(b,202,531,244),sl=place(b,203,883,247);
    const uk=place(a,k,72,46);
    path(uk,maize,farm,place(b,82,704,246),sl,place(b,83,997,88));
    inputs(maize,4,72,169,123,e=>kind[e]===0,[uk]);
    inputs(farm,2,390,45,125,e=>kind[e]===1,[maize]);
    path(sl,place(b,61,991,414));path(maize,place(b,196,469,419),place(b,77,620,481),place(b,197,784,484),place(b,76,961,527));
  }else{
    const seed=place(a,112,107,258),mill=place(a,233,327,251),oil=place(a,114,530,130),meal=place(a,113,529,403);
    path(seed,mill,oil);path(mill,meal);path(oil,place(b,114,782,34));
    for(const [v,yy] of [[oil,156],[meal,394]])outs[v].filter(e=>kind[e]===0&&dst[e]!==idx(b,114)).slice(0,4).forEach((e,j)=>{add(dst[e],j%2?991:787,yy+Math.floor(j/2)*117-(j%2)*64);line(e)});
    inputs(seed,1,100,62,0,e=>kind[e]>=2);
  }
  bounds=[-37,-28,1117,645];
}
const add=(i,x,y)=>{positions.set(i,{x,y});return i};
function line(e){lines.push({e,u:src[e],v:dst[e],k:kind[e]})}
function cluster(ar,x,y,label,c,max=8){
  const n=ar.length;
  const points=[];
  for(let r=-8;r<=8;r++)for(let j=-9;j<=9;j++){
    const u=j+(Math.abs(r)%2)*.5,v=r*.875;
    points.push({u,v,d:u*u/2.25+v*v})
  }
  const pts=points.sort((a,b)=>a.d-b.d).slice(0,n).sort((a,b)=>a.v-b.v||a.u-b.u);
  const extent=Math.max(1,...pts.map(p=>Math.abs(p.v)));
  const dx=Math.min(30,69/extent,111/Math.max(1,...pts.map(p=>Math.abs(p.u))));
  boxes.push({x,y:y-extent*dx-26,label,c});
  ar.forEach((i,j)=>add(i,x+pts[j].u*dx,y+pts[j].v*dx));
}
function makeLayout(){
  positions=new Map();lines=[];boxes=[];
  const s=state;
  if(s.mode==='all'||s.mode==='country'){
    const global=s.mode==='all';
    for(let g=0;g<9;g++){
      let ar=M.names.map((_,k)=>k).filter(k=>fam[k]===g&&lists[k].length);
      if(!global)ar=ar.map(k=>idx(s.a,k)).filter(i=>ins[i].length+outs[i].length);
      if(ar.length)cluster(ar,160+Math.floor(g/3)*345,132+(g%3)*224,groups[g],colors[g]);
    }
    if(global){
      const pool=[...agg.entries()].map(([j,es])=>({u:Math.floor(j/243),v:j%243,k:kind[es[0]],es})).sort((a,b)=>b.es.length-a.es.length);
      const count={}; for(const l of pool){const k=l.v+'_'+(l.k===1);count[k]=(count[k]||0)+1;if(count[k]<=2||s.full)lines.push(l)}
    }else for(const i of positions.keys())for(const e of outs[i])if(kind[e]&&positions.has(dst[e]))lines.push({e,u:i,v:dst[e],k:kind[e]});
    bounds=[0,-6,1010,666];
  }else if(s.mode==='layer'){
    const ar=lists[s.k],sub=continents.map((_,g)=>ar.filter(i=>region(i)===g));
    const layout=[[164,177],[505,158],[850,177],[326,438],[696,438]];
    sub.forEach((l,g)=>{if(l.length)cluster(l,...layout[g],continents[g]+' · '+l.length,palette[g],10)});
    for(const i of ar)outs[i].filter(e=>!kind[e]).slice(0,s.full?8:2).forEach(line);
    bounds=[0,0,1010,595];
  }else if(s.mode==='group'){
    const ar=M.names.map((_,k)=>k).filter(k=>fam[k]===s.g&&lists[k].length);
    const cols=Math.min(6,Math.ceil(Math.sqrt(ar.length*1.3)));
    ar.forEach((k,j)=>add(k,95+172*(j%cols),62+122*Math.floor(j/cols)));
    agg.forEach((es,j)=>{const u=Math.floor(j/243),v=j%243;if(positions.has(u)&&positions.has(v))lines.push({u,v,es,k:kind[es[0]]})});
    bounds=[0,0,cols*172+18,Math.ceil(ar.length/cols)*122+18];
  }else if(s.mode==='case')createTrail();
  else{
    const j=s.i;
    const pick=arr=>[...new Set([0,1,2,3].flatMap(k=>arr.filter(e=>kind[e]===k).slice(0,s.limit)))];
    const left=pick(ins[j]),right=pick(outs[j]),both=left.map(e=>src[e]).filter(i=>right.some(e=>dst[e]===i));
    const sides=[left.map(e=>src[e]),right.map(e=>dst[e]).filter(i=>!both.includes(i))];
    let h=Math.max(530,Math.max(...sides.map(l=>(l.length>5?Math.ceil(l.length/2):l.length)))*119+35);
    add(j,510,h/2);
    sides.forEach((ar,t)=>{
      const rows=Math.ceil(ar.length/2),size=ar.length>5?2:1;
      ar.forEach((i,z)=>{
        const x=(size===2?107+(z%2)*182:182);
        add(i,t?1020-x:x,h/2+(Math.floor(z/size)-(Math.ceil(ar.length/size)-1)/2)*Math.min(133,(h-108)/Math.max(1,Math.ceil(ar.length/size)-1)))
      })
    });
    [...left,...right].forEach(line);bounds=[0,-10,1020,h+30];
  }
}
const generic=()=>['all','group'].includes(state.mode);
const dense=()=>['all','country','layer'].includes(state.mode);
const text=(x,y,t,sz=15,fill='#1c433c',weight=600)=>'<text x="'+x+'" y="'+y+'" fill="'+fill+'" stroke="#f9fbf6" stroke-width="5" stroke-linejoin="round" paint-order="stroke" text-anchor="middle" font-size="'+sz+'" font-weight="'+weight+'">'+t+'</text>';
const circle=(r,c,s='none',w=0)=>'<circle r="'+r+'" fill="'+c+'" stroke="'+s+'" stroke-width="'+w+'"/>';
function nodeLabel(i){return generic()?M.names[i]:state.mode==='layer'?an(i):title(i)}
function edgeLabel(l){return nodeLabel(l.u)+' → '+nodeLabel(l.v)+'　'+(l.es?l.es.length+' 条生产关系':edgeNames[l.k]+' · '+(l.k<2?pct(params[l.e]):sig(params[l.e])))}
function loss(i,t=9){return base&&i<N&&base[t][i]>0?Math.max(0,1-sim.series[t][i]/base[t][i]):null}
function paint(){
  if(Supply.active())return Supply.paint();
  if(isTrade()){drawTrade();return}
  delete graph.dataset.hover;
  const gen=generic(),small=dense();
  const rad=i=>small?(state.mode==='layer'?7.6:10.6):(i===focus?26:21);
  const radius=i=>rad(i)+(gen?i>=125:i>=N?1:0);
  const lossOn=i=>sim&&!gen&&i<N&&loss(i,sim.t)>.000001;
  let content='',labels='',edges='';
  for(const b of boxes)labels+='<g transform="translate('+b.x+','+b.y+')">'+text(0,0,b.label,19,'#23483e',700)+'</g>';
  for(const [n,l] of lines.entries()){
    const p=positions.get(l.u),q=positions.get(l.v);
    if(!p||!q)continue;
    const dx=q.x-p.x,dy=q.y-p.y,d=Math.hypot(dx,dy)||1,ux=dx/d,uy=dy/d;
    const r=radius(l.u)+2,f=radius(l.v)+4;
    const x=p.x+r*ux,y=p.y+r*uy,a=q.x-f*ux,b=q.y-f*uy;
    let bending=small?Math.min(48,d*.1):Math.min(58,d*.15);
    if(state.mode==='case'&&state.p===0&&l.u===idx(state.b,106)&&l.v===idx(state.b,196))bending=54;
    const mx=(x+a)/2-uy*bending, my=(y+b)/2+ux*bending;
    const path='M'+x+' '+y+' Q '+mx+' '+my+' '+a+' '+b;
    const selected=n===selectedEdge, on=l.u===focus||l.v===focus;
    const alpha=selected?1:small?on?.94:(focus!==-1?.045:(state.mode==='layer'?.17:.31)):.8;
    const w=selected?3.7:small?on?2.3:1.15:2.1;
    edges+='<g data-l="'+n+'" cursor="pointer"><path d="'+path+'" stroke="transparent" stroke-width="'+(small?5:15)+'" fill="none"/><path d="'+path+'" opacity="'+alpha+'" stroke="'+strokes[l.k]+'" fill="none" stroke-width="'+w+'" '+(l.k===3?'stroke-dasharray="4 3"':'')+' marker-end="url(#arrow'+l.k+')" /></g>';
  }
  for(const [i,p] of positions){
    const k=gen?i:typ(i),prod=k<125,r=rad(i),c=state.mode==='layer'?palette[region(i)]:colors[fam[k]];
    const sel=i===focus,hit=lossOn(i),hue=hit?'#bd4a2b':c;
    content+='<g data-i="'+i+'" transform="translate('+p.x+' '+p.y+')" cursor="pointer" class="vertex">';
    if(sel)content+=circle(r+7,'#ffffff','#164c43',2);
    if(prod)content+=circle(r,'#fff',hue,small?1.6:2.2)+circle(r-1.2,hue+'21');
    else content+='<rect width="'+(1.6*r)+'" height="'+(1.6*r)+'" x="'+(-.8*r)+'" y="'+(-.8*r)+'" transform="rotate(45)" rx="'+(r*.23)+'" fill="'+hue+'" stroke="#fff" stroke-width="1.2"/>';
    if(small)content+=prod?circle(4.2,hue):'<path d="M-5 0h10M0 -5v10" stroke="white" stroke-width="1.7"/>';
    else if(prod)content+='<g fill="'+hue+'"><path d="M-1 6Q-15 5 -14 -7Q-1 -7 -1 6M1 3Q0 -11 14 -12Q15 1 1 3"/><path d="M0 11V0" stroke="'+hue+'" stroke-width="2.5"/></g>';
    else content+='<path d="M-11 -3L0 -9L11 -3L0 3Z M-11 2L0 8L11 2" stroke="white" fill="none" stroke-width="2"/>';
    if(small)content+='<g class="tiny" pointer-events="none">'+text(0,4,(state.mode==='layer'?an(i):M.names[k]).slice(0,5),5.4,'#143f38',600)+'</g>';
    if(!small){
      content+=text(0,r+24,gen?M.names[k]:name(i),gen&&M.names[k].length>8?14:16);
      if(!gen)content+=text(0,r+43,an(i),14,'#59726b',500);
      if(hit)content+=text(r+27,-9,'−'+pct(loss(i,sim.t)).replace('<','&lt;'),14,'#ae3e26');
    }
    content+='</g>';
  }
  $('world').innerHTML=edges+labels+content;
}
function transform(){
  if(Net.active())return NetCanvas.draw();
  $('world').classList.toggle('magnified',zoom>2.3);
  $('world').setAttribute('transform','translate('+tx+','+ty+') scale('+zoom+')');
  $('scale').textContent=Math.round(zoom*100)+'%';
  if(Supply.active())Supply.rescale();
}
let lastFitWidth,lastFitHeight;
function fit(){
  const r=$('viewport').getBoundingClientRect(),[x,y,w,h]=bounds;
  lastFitWidth=r.width;lastFitHeight=r.height;
  if(Net.active())return NetCanvas.fit();
  zoom=Math.min((r.width-14)/w,(r.height-12)/h);
  if(state.mode==='supply')zoom=Math.min(1.6,zoom);
  tx=(r.width-zoom*w)/2-x*zoom;ty=(r.height-zoom*h)/2-y*zoom;transform();
}
function magnify(f,x=$('viewport').clientWidth/2,y=$('viewport').clientHeight/2){
  const z=Math.max(.07,Math.min(Net.active()?65:Supply.active()?18:8,zoom*f));tx=x-(x-tx)*z/zoom;ty=y-(y-ty)*z/zoom;zoom=z;transform();
}
function render(){
  tradeUI();
  Supply.ui();
  Net.ui();
  if(Net.active())return Net.render();
  if(Supply.active())return Supply.render();
  if(isTrade()){
    positions=new Map();lines=[];boxes=[];
    $('back').disabled=!historyStack.length;
    layoutTrade();paint();fit();inspect();$('tip').hidden=true;
    $('graph').setAttribute('aria-label',$('title').textContent);
    return;
  }
  makeLayout();
  const s=state;
  $('title').textContent=s.mode==='all'?'全球生产网络':s.mode==='country'?areaNames[s.a]+' · 国内生产':s.mode==='layer'?M.names[s.k]+' · 地区分布':s.mode==='group'?groups[s.g]:s.mode==='case'?presets[s.p].title:title(s.i);
  $('counts').textContent=positions.size+' 个'+(generic()?'类别':'节点')+' · '+lines.length+' 条示意连线';
  $('back').disabled=!historyStack.length;$('home').disabled=s.mode==='all'&&!sim;
  $('country').value=s.mode==='country'?s.a:-1;$('group').value=s.mode==='group'?s.g:-1;
  $('legend').innerHTML='<span><i style="--c:#fff;border:2px solid #36816c"></i>产品</span><span><i class="diamond" style="--c:#36816c"></i>工序</span>'+
  (s.mode==='layer'?continents.map((n,i)=>'<span><i style="--c:'+palette[i]+'"></i>'+n+'</span>').join(''):edgeNames.map((n,k)=>'<span><b style="font-size:17px;color:'+strokes[k]+'">'+(k===3?'⇢':'⟶')+'</b>'+n+'</span>').join(''))+(sim&&!generic()?'<span class="loss">红色 · 供应减少</span>':'');
  $('tip').hidden=true;paint();fit();inspect();$('graph').setAttribute('aria-label',$('title').textContent);
}
const typeRow=k=>row(M.names[k],'layer:'+k,k<125?'产品':'生产工序',lists[k].length+' 地区',colors[fam[k]]);
const placeRow=i=>row(an(i),'node:'+i,'',i<N?qty(i,X[i]):ins[i].length+' 种投入',palette[region(i)]);
function edgePanel(e){
  const a=src[e],b=dst[e],k=kind[e],v=params[e];
  return '<div class="kicker">'+edgeNames[k]+'　/　'+id(a)+' → '+id(b)+'</div><h2>'+name(a)+' → '+name(b)+'</h2><p>'+an(a)+' → '+an(b)+'</p>'+
    grid([['首轮数量',qty(k===1?a:b,flow[e])],[['占来源地出口','占该产品生产用途','单位投入产出','外生产出量'][k],k<2?pct(v):k===2?sig(v):val(v)]])+
    (k===0?'<p>该线路占'+an(b)+'这项产品模型首轮进口量的 <b>'+pct(flow[e]/imports[b])+'</b>。来源地的出口分配比例和目的地的进口依赖度使用不同分母。</p>':
      k===1?'<p>用于生产的'+name(a)+'中有 '+pct(v)+' 进入「'+name(b)+'」。这项投入占工序汇总投入量的 '+pct(flow[e]/food[b])+'。</p>':
      k===2?'<p>模型将该工序所有投入的合计乘以 '+sig(v)+'，得到这项产出。系数是单位产出率，不是市场份额。</p>':'<p>该项产出在模型中独立于已记录的投入量，现实生产仍可能需要其他投入。</p>')+
    '<hr><small>原始参数　sparse_'+['trade','nu','alpha','beta'][k]+'.mtx</small><h3>沿关系继续探索</h3>'+[a,b].map(i=>row(title(i),'node:'+i,id(i),'展开')).join('')+button('返回节点详情','clear','block');
}
function inspect(start=0,dir){
  if(Supply.active())return Supply.inspect();
  if(isTrade()){inspectTrade();return}
  const s=state,i=focus;let h='';
  if(selectedEdge>=0){
    const l=lines[selectedEdge];
    h=l.es?'<div class="kicker">合并关系 · '+l.es.length+' 条</div><h2>'+M.names[l.u]+' → '+M.names[l.v]+'</h2><p>按地区查看具体的生产关系和参数。</p>'+pageRows(l.es,e=>row(an(src[e]),'edge:'+e,edgeNames[kind[e]],kind[e]===1?pct(params[e]):sig(params[e])),start):edgePanel(l.e);
  }else if(i>=0&&!generic()){
    const prod=i<N;
    h='<div class="kicker">'+an(i)+'　/　'+id(i)+'　·　'+(prod?'产品':'工序')+'</div><h2>'+name(i)+'</h2><small>'+M.en[typ(i)]+'</small>';
    if(sim&&prod&&loss(i,sim.t)!==null&&sim.watch!==i)h+=trend(i);
    if(prod)h+=grid([['初始可用量',qty(i,X[i])],['首轮进口',qty(i,imports[i])],['生产分配',pct(D[i])],['出口分配',pct(E[i])]]);
    else h+=grid([['投入种类',ins[i].length],['产出种类',outs[i].length]]);
    h+='<div class="pair">'+button('展开上下游','node:'+i,'primary')+(prod&&!sim?button('全球贸易','layer:'+typ(i)):button('跨地区对照','layer:'+typ(i)))+(prod&&produces[i]?button('模拟减产','shock:'+i):'')+'</div>';
    if(prod&&!sim)h+=button('查看该地区的进出口地图','tradeNode:'+i,'block');
    if(!dir)dir=ins[i].length?'in':'out';
    const arr=dir==='in'?ins[i]:outs[i];
    h+='<div class="tabs">'+button('上游 '+ins[i].length,'in:0',dir==='in'?'sel':'')+button('下游 '+outs[i].length,'out:0',dir==='out'?'sel':'')+'</div><small>按首轮实物数量排列 · 点行查看边权</small>'+
      (arr.length?pageRows(arr,e=>{
        const j=dir==='in'?src[e]:dst[e];
        return row(title(j),'edge:'+e,edgeNames[kind[e]],qty(kind[e]===1?src[e]:dst[e],flow[e]),strokes[kind[e]])
      },start,dir):'<p>这个方向没有记录。</p>');
    if(s.mode==='node')h+='<p>画布保留每种关系每个方向前 '+s.limit+' 条。双向邻居只画一个节点。</p>'+button(s.limit===6?'增加到每类 12 条':'恢复每类 6 条','limit','block');
  }else if(s.mode==='all'){
    h='<div class="kicker">FABIO　/　2013</div><h2>沿生产链探索</h2><p>圆点代表产品，菱形代表生产工序。选择产品查看国际贸易，选择工序查看各地投入和产出。</p>'+grid([['产品类别','125'],['生产工序','118']])+
      groups.map((n,g)=>row(n,'group:'+g,'',M.family.filter(v=>v===g).length+' 类',colors[g])).join('')+
      '<p>全图合并地区，'+(s.full?'已展示全部合并生产联系。':'每个目标类别最多展示两条覆盖地区较多的生产联系。')+'颜色表示主题分组。</p>'+button(s.full?'精简生产连线':'显示全部合并生产联系','full','block');
  }else if(s.mode==='group'){
    h='<div class="kicker">产品与工序索引</div><h2>'+groups[s.g]+'</h2><p>选中任意类别，查看其地区分布。</p>'+[...positions.keys()].map(typeRow).join('');
  }else if(s.mode==='country'){
    h='<div class="kicker">'+M.codes[s.a]+'　/　国内生产</div><h2>'+areaNames[s.a]+'</h2><p>选取节点即可继续追踪国际贸易。下列产品按连接数排序。</p>'+button('查看该地区全部贸易','tradeArea:'+s.a,'block')+pageRows([...positions.keys()].sort((a,b)=>ins[b].length+outs[b].length-ins[a].length-outs[a].length),j=>row(name(j),'node:'+j,id(j),ins[j].length+outs[j].length+' 条'),start);
  }else if(s.mode==='layer'){
    h='<div class="kicker">'+(s.k<125?'产品 · 国际贸易':'工序 · 地区分布')+'</div><h2>'+M.names[s.k]+'</h2><p>'+M.en[s.k]+'</p><p>'+ (s.k<125?'每个点代表一个地区，每个出口地最多画出 '+(s.full?8:2)+' 条流量最大的贸易边。列表按初始可用量排序。':'工序只在地区内部转换产品。选择地区查看原料与产出，列表按投入种类数排序。')+'</p>'+(s.k<125?button(s.full?'每地显示两条贸易边':'每地显示八条贸易边','full','block'):'')+'<h3>'+lists[s.k].length+' 个地区</h3>'+pageRows(lists[s.k],placeRow,start);
  }
  $('panel').innerHTML=h;
  if(start===0)$('panel').parentNode.scrollTop=0;
  if(start>0)$('panel').scrollTop=0;
}
function jump(action){
  const [key,n]=action.split(':'),i=Number(n);
  $('hits').hidden=true;
  if(Net.act(action))return;
  if(Supply.act(action))return;
  if(tradeAction(key,i))return;
  if(key==='full')navigate({mode:state.mode,k:state.k,full:!state.full});
  if(key==='layer')layer(i);
  if(key==='group')navigate({mode:'group',g:i});
  if(key==='country')navigate({mode:'country',a:i});
  if(key==='node')nodeView(i);
  if(key==='edge'){$('panel').innerHTML=edgePanel(i);$('panel').parentNode.scrollTop=$('panel').offsetTop-$('panel').parentNode.offsetTop;}
  if(key==='clear'){selectedEdge=-1;inspect();paint()}
  if(['in','out','more'].includes(key))inspect(i,key==='more'?undefined:key);
  if(key==='limit')navigate({mode:'node',i:state.i,limit:state.limit===6?12:6,focus:state.i});
  if(key==='shock')startLab(area(i),typ(i));
  if(key==='watch'){sim.watch=i;nodeView(i);showResult()}
  if(key==='csv')exportLoss();
  if(key==='more'||key==='in'||key==='out')$('panel').parentNode.scrollTop=$('result').offsetHeight;
}
const searchKey=s=>s.toLowerCase().replace(/[\s,，·/()（）-]/g,'');
const areaKeys=areaNames.map((s,a)=>[s,M.areas[a],M.codes[a],s==='中国大陆'?'中国':'',s==='美国'?'美国':''].map(searchKey).filter(Boolean));
const itemKeys=M.names.map((s,k)=>[s,M.en[k],({106:'黄豆',51:'玉米',104:'大豆粕',225:'大豆榨油',196:'养猪',202:'养鸡',83:'鸡肉',77:'猪'})[k]||''].map(searchKey).filter(Boolean));
function search(){
  const q=searchKey($('q').value),box=$('hits');
  if(!q){box.hidden=true;box.innerHTML='';return}
  if(Net.active())return Net.search(q,box);
  let found=[];
  if(Supply.active())found=Supply.searchPairs(q);
  const match=(s,words)=>words.some(w=>w.includes(s));
  if(/^[ip]\d+$/.test(q)){
    const i=Number(q.slice(1))-1+(q[0]==='p'?N:0);
    if(i>=0&&i<size&&id(i).toLowerCase()===q&&(ins[i].length||outs[i].length))found.push(row(title(i),'node:'+i,id(i)));
  }else{
    const hitTypes=itemKeys.map((_,k)=>k).filter(k=>match(q,itemKeys[k])&&lists[k].length);
    hitTypes.sort((a,b)=>Number(itemKeys[b].includes(q))-Number(itemKeys[a].includes(q)));
    const hitCountries=areaKeys.map((_,a)=>a).filter(a=>match(q,areaKeys[a])&&live.some(i=>area(i)===a));
    hitCountries.slice(0,5).forEach(a=>found.push(row(areaNames[a],'country:'+a,M.areas[a],'地区')));
    hitTypes.slice(0,8).forEach(k=>found.push(isTrade()&&k<125?row(M.names[k],'tradeProduct:'+k,'产品','国际贸易'):typeRow(k)));
    const comb=[];
    for(const i of live){
      const a=area(i),k=typ(i);
      if(areaKeys[a].some(w=>{const r=q.startsWith(w)?q.slice(w.length):q.endsWith(w)?q.slice(0,-w.length):'';return r&&match(r,itemKeys[k])}))comb.push(i);
    }
    comb.sort((a,b)=>{
      const score=i=>Math.min(...areaKeys[area(i)].map(w=>Math.min(...itemKeys[typ(i)].map(z=>w+z===q||z+w===q?0:1))));
      return score(a)-score(b);
    });
    const rr=[...comb,...hitTypes.flatMap(k=>lists[k].slice(0,4))];
    for(const i of rr.slice(0,16))found.push(row(title(i),(isTrade()&&i<N?'tradeNode:':'node:')+i,M.en[typ(i)],id(i)));
  }
  box.innerHTML=found.join('')||'<p style="padding:10px">没有匹配的活跃节点。试试「中国大豆」或「玉米」。</p>';
  box.hidden=false;
}
// A process shock scales joint outputs only. A route shock scales actual deliveries.
// Neither extension reallocates the unused inputs or the withheld trade flow.
function simulate(a=-1,k=-1,f=0,process=-1,route=-1,supplier=-1,redirect=0){
  let trade=params;
  if(route>=0&&supplier>=0&&redirect>0){
    trade=params.slice(0,M.counts[0]);
    const to=Net.edge(supplier,dst[route]);
    if(to==null||supplier===src[route])throw Error('无效调货来源');
    let delta=0;
    for(const e of outs[supplier]){
      if(kind[e]!==0||e===to)continue;
      delta+=params[e]*redirect;trade[e]*=1-redirect;
    }
    trade[to]+=delta;
  }
  const rows=[];let x=X;
  for(let t=0;t<10;t++){
    const next=new Float64Array(N),inputs=new Float64Array(size);
    let e=M.counts[0];
    for(let j=e+M.counts[1];e<j;e++)inputs[dst[e]]+=params[e]*D[src[e]]*x[src[e]];
    for(let j=e+M.counts[2];e<j;e++)next[dst[e]]+=params[e]*inputs[src[e]]*(src[e]===process?1-f:1);
    for(;e<total;e++)next[dst[e]]+=params[e]*(src[e]===process?1-f:1);
    if(t===0)for(let i=0;i<N;i++)next[i]+=S[i];
    if(a>=0)for(let z=0;z<125;z++)if(k===-1||z===k)next[a*125+z]*=1-f;
    for(let j=0;j<M.counts[0];j++)next[dst[j]]+=trade[j]*E[src[j]]*x[src[j]]*(j===route?1-f:1);
    rows.push(next);x=next;
  }
  return rows;
}
function cropOptions(k=-1){
  const a=+$('origin').value;
  $('crop').innerHTML=option(-1,'全部农产品')+M.names.slice(0,125).map((s,j)=>produces[idx(a,j)]?option(j,s):'').join('');
  $('crop').value=produces[idx(a,k)]&&k>=0?k:-1;
}
function startLab(a,k){
  if(Supply.active()&&a===undefined){
    const target=Supply.shockTarget();
    if(target!==undefined){a=area(target);k=typ(target)}
  }
  if(a===undefined){
    if(isTrade()&&state.k>=0&&market.selected&&produces[idx(market.selected.u,state.k)]){a=market.selected.u;k=state.k}
    else if(isTrade()&&state.a>=0&&(state.k===-1||produces[idx(state.a,state.k)])&&[...$('origin').options].some(o=>+o.value===state.a)){a=state.a;k=state.k}
    else if(isTrade()&&market.routes.length){
      const r=market.routes.find(r=>state.k<0||produces[idx(r.u,state.k)]);
      a=r?r.u:M.codes.indexOf('UKR');k=r?state.k:51;
    }
    else if(state.mode==='case'){const c=presets[state.p];a=state.a;k=c.item}
    else if(!generic()&&focus>=0&&focus<N&&produces[focus]){a=area(focus);k=typ(focus)}
    else{trail(1);a=state.a;k=51}
  }
  $('lab').hidden=false;document.body.classList.add('lab');
  $('origin').value=a;cropOptions(k);$('simulate').classList.add('active');$('explore').classList.remove('active');
  calculate();
}
function calculate(){
  if(!base)base=simulate();
  const a=+$('origin').value,k=+$('crop').value,f=$('severity').value/100;
  const c=presets.find(v=>M.codes[a]===v.origin&&v.item===k);
  const watch=c?idx(M.codes.indexOf(c.recv),c.end):null;
  sim={a,k,f,series:simulate(a,k,f),t:9,watch};
  if(c&&!(state.mode==='case'&&presets[state.p]===c))trail(presets.indexOf(c));
  if(!c&&(k===-1||state.mode!=='node'||state.i!==idx(a,k)))k===-1?navigate({mode:'country',a}):nodeView(idx(a,k));
  $('run').textContent='重新计算';showResult();paint();inspect();
}
function trend(i){
  const series=base.map((_,t)=>loss(i,t)),m=Math.max(.001,...series);
  return '<div class="spread"><small>第 '+(sim.t+1)+' 轮可用量损失</small><b class="loss">'+pct(series[sim.t])+'</b></div><svg class="chart" viewBox="0 0 280 63">'+series.map((v,t)=>'<rect x="'+(28*t+2)+'" y="'+(43-40*v/m)+'" rx="2" width="23" height="'+Math.max(1,40*v/m)+'" fill="'+(t===sim.t?'#b44926':'#e9b89f')+'"/><text x="'+(28*t+13)+'" y="58" text-anchor="middle" font-size="11" fill="#506d61">'+(t+1)+'</text>').join('')+'</svg>'+
    '<small>基准 '+qty(i,base[sim.t][i])+'　→　冲击后 '+qty(i,sim.series[sim.t][i])+'</small>';
}
function showResult(){
  const {a,k,f,t}=sim,el=$('result');
  const ranking=live.filter(i=>i<N&&area(i)!==a&&loss(i,t)>1e-9).sort((i,j)=>loss(j,t)-loss(i,t));
  const watch=sim.watch??ranking[0];
  el.hidden=false;
  el.innerHTML='<div class="kicker">生产冲击　/　全网络推演</div><h2>'+areaNames[a]+' · '+(k<0?'全部产品':M.names[k])+'</h2><p>连续减产 '+pct(f)+' · 固定贸易与生产配比</p><select id="time" aria-label="模拟轮次">'+base.map((_,j)=>option(j,'第 '+(j+1)+' 轮 / 共 10 轮')).join('')+'</select>'+
    (watch!=null?'<h3>'+title(watch)+'</h3>'+trend(watch):'')+'<h3>其他地区 · 相对损失前五</h3>'+
    (ranking.length?ranking.slice(0,5).map(i=>row(title(i),'watch:'+i,'',pct(loss(i,t)))).join(''):'<p>本轮还没有可测的跨地区损失。</p>')+
    button('导出本轮全网结果 CSV ↓','csv','block')+'<p>比较同轮基准与冲击情景，未按实物总量加权。首轮冲击可在后续轮次传播。</p>';
  $('time').value=t;$('time').onchange=e=>{sim.t=+e.target.value;showResult();paint();inspect()};
}
function stopLab(){
  sim=null;$('result').hidden=$('lab').hidden=true;
  document.body.classList.remove('lab');$('simulate').classList.remove('active');$('explore').classList.add('active');paint();inspect();
}
function download(file,str,mime){
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([str],{type:mime}));a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
function exportLoss(){
  const {a,k,f,t}=sim;
  const values=['冲击地,减产产品,减产比例,轮次,编号,地区,产品,基准可用量,冲击后可用量,相对损失'];
  for(let i=0;i<N;i++)values.push([areaNames[a],M.names[k]||'全部',f,t+1,id(i),an(i),name(i),base[t][i],sim.series[t][i],loss(i,t)].join(','));
  download('FABIO-2013-round'+(t+1)+'.csv','\ufeff'+values.join('\r\n'),'text/csv;charset=utf-8');
}
function choose(i){
  if(generic())return layer(i);
  if(focus===i&&selectedEdge<0)return nodeView(i);
  focus=i;selectedEdge=-1;if(sim&&i<N&&base[sim.t][i]>0){sim.watch=i;showResult()}paint();inspect();
  if(innerWidth<=820&&!document.body.classList.contains('wide'))$('panel').scrollIntoView({behavior:'smooth',block:'start'});
}
$('defs').innerHTML=strokes.map((c,i)=>'<marker id="arrow'+i+'" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="'+c+'"/></marker>').join('');
$('q').oninput=search;$('q').onfocus=search;
$('query').onsubmit=e=>{e.preventDefault();search();$('hits').querySelector('button')?.click()};
document.addEventListener('click',e=>{
  if(!e.target.closest('.search'))$('hits').hidden=true;
  const b=e.target.closest('button');
  if(!b||!live.length)return;
  if(b.closest('#hits'))$('q').value='';
  if(b.dataset.do)jump(b.dataset.do);
  if(b.dataset.case!==undefined){trail(+b.dataset.case);if(sim)startLab()}
});
$('guide').onclick=()=>$('help').showModal();$('close').onclick=()=>$('help').close();
$('country').onchange=e=>+e.target.value<0?navigate({mode:'all'}):navigate({mode:'country',a:+e.target.value});
$('group').onchange=e=>+e.target.value<0?navigate({mode:'all'}):navigate({mode:'group',g:+e.target.value});
$('fit').onclick=fit;$('plus').onclick=()=>magnify(1.3);$('minus').onclick=()=>magnify(1/1.3);
$('wide').onclick=()=>{document.body.classList.toggle('wide');fit()};
$('back').onclick=back;$('home').onclick=()=>{if(Net.active())return NetCanvas.top();if(Supply.active()){Supply.home();return}if(isTrade()){openTrade(state.k);return}if(sim)stopLab();navigate({mode:'all'})};
$('simulate').onclick=()=>startLab();$('explore').onclick=()=>sim?stopLab():navigate({mode:'all'});
$('run').onclick=calculate;$('stop').onclick=stopLab;
$('origin').onchange=()=>cropOptions(+$('crop').value);
$('severity').oninput=e=>{$('percent').textContent=e.target.value+'%'};
$('lab').oninput=()=>$('run').textContent='应用新设置';
$('save').onclick=()=>{
  if(Net.active())return NetCanvas.save();
  const svg=$('graph').cloneNode(true);
  svg.querySelectorAll('.tiny').forEach(el=>el.remove());
  svg.querySelectorAll('[style]').forEach(el=>el.removeAttribute('style'));
  svg.setAttribute('xmlns','http://www.w3.org/2000/svg');
  const boundsNow=$('world').getBBox();
  const {y,height:h}=boundsNow;
  const w=Math.max(Supply.active()?630:0,boundsNow.width),x=boundsNow.x-(w-boundsNow.width)/2;
  svg.setAttribute('viewBox',[x-25,y-75,w+50,h+130].join(' '));svg.setAttribute('width',w+50);svg.setAttribute('height',h+130);
  svg.setAttribute('font-family','Microsoft YaHei, sans-serif');
  svg.querySelector('#world').removeAttribute('transform');
  svg.insertAdjacentHTML('afterbegin','<rect x="'+(x-25)+'" y="'+(y-75)+'" width="'+(w+50)+'" height="'+(h+130)+'" fill="#f9fbf6"/>'+text(x+w/2,y-34,$('title').textContent+(sim?'　'+areaNames[sim.a]+' '+(M.names[sim.k]||'全品类')+'减产'+pct(sim.f)+' · 第'+(sim.t+1)+'轮':''),19)+text(x+w/2,y+h+31,'FABIO 2013  /  Laber et al. 2023  /  CC BY 4.0',13));
  if(isTrade()){
    svg.insertAdjacentHTML('beforeend',text(x+w/2,y-10,$('counts').textContent+' · '+$('coverage').textContent+' · '+(state.k<0?'按产品种类计':'按首轮贸易量计'),14));
  }
  if(Supply.active())Supply.exportSVG(svg,x,y,w);
  download('food-network.svg',new XMLSerializer().serializeToString(svg),'image/svg+xml');
};
window.onkeydown=e=>{
  if(e.key!=='Escape'||$('help').open)return;
  if(!$('hits').hidden){$('hits').hidden=true;return}
  if(document.body.classList.contains('wide'))$('wide').click();else back()
};
const graph=$('graph'),ptr=new Map();
let drag,pinch;
function point(e){const r=graph.getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top}}
function distance(){const [a,b]=ptr.values();return Math.hypot(a.x-b.x,a.y-b.y)}
graph.addEventListener('wheel',e=>{e.preventDefault();const p=point(e);magnify(Math.exp(-Math.max(-170,Math.min(170,e.deltaY))*.002),p.x,p.y)},{passive:false});
graph.onpointerdown=e=>{
  if(!positions)return;
  graph.setPointerCapture(e.pointerId);
  const p=point(e);ptr.set(e.pointerId,p);
  if(ptr.size>1){drag=null;pinch=distance();return}
  const hit=e.target.closest('[data-i],[data-l]'),i=hit?.dataset.i,l=hit?.dataset.l;
  drag={x:p.x,y:p.y,tx,ty,i,l,good:hit?.dataset.good,origin:i!=null?{...positions.get(+i)}:null,moved:false};
};
graph.onpointermove=e=>{
  const p=point(e);
  if(ptr.has(e.pointerId))ptr.set(e.pointerId,p);
  if(ptr.size>1){const d=distance();if(pinch>0)magnify(d/pinch,p.x,p.y);pinch=d;return}
  if(!drag){
    const s=e.target.closest('[data-i],[data-l]');
    if(Supply.active())return Supply.hover(e,s);
    if(isTrade()){
      if(s)tip(e,tradeTip(s));else $('tip').hidden=true;
      return;
    }
    if(dense()){
      const hovered=s?.dataset.i;
      if(graph.dataset.hover!==(hovered??'')){
        graph.dataset.hover=hovered??'';
        const connected=new Set([+hovered]);
        for(const l of graph.querySelectorAll('[data-l]')){
          const edge=lines[+l.dataset.l],on=edge.u===+hovered||edge.v===+hovered;
          l.style.opacity=hovered==null?'':on?'1':'.13';
          const path=l.lastElementChild;
          path.style.opacity=on?'1':'';
          path.style.strokeWidth=on?'2.4':'';
          if(on){connected.add(edge.u);connected.add(edge.v)}
        }
        for(const node of graph.querySelectorAll('[data-i]'))node.style.opacity=hovered==null||connected.has(+node.dataset.i)?'1':'.28';
      }
    }
    if(s)tip(e,s.dataset.i!=null?nodeLabel(+s.dataset.i)+' · '+(generic()?lists[+s.dataset.i].length+' 个地区':id(+s.dataset.i)):edgeLabel(lines[+s.dataset.l]));
    else $('tip').hidden=true;
    return
  }
  const dx=p.x-drag.x,dy=p.y-drag.y;
  if(!drag.moved&&Math.hypot(dx,dy)<4)return;
  drag.moved=true;$('tip').hidden=true;
  if(drag.i!=null&&!isTrade()&&state.mode!=='panorama'){add(+drag.i,drag.origin.x+dx/zoom,drag.origin.y+dy/zoom);paint()}
  else{tx=drag.tx+dx;ty=drag.ty+dy;transform()}
};
graph.onpointerup=e=>{
  ptr.delete(e.pointerId);const d=drag;drag=null;$('tip').hidden=true;
  if(!d||d.moved)return;
  if(Supply.active())return Supply.pick(d);
  if(isTrade()){selectTrade(d);return}
  if(d.i!=null)choose(+d.i);
  else if(d.l!=null){selectedEdge=+d.l;paint();inspect();$('panel').parentNode.scrollTop=$('result').offsetHeight}
};
graph.onpointercancel=e=>{ptr.delete(e.pointerId);drag=null};graph.onpointerleave=()=>{$('tip').hidden=true;if(Supply.active())Supply.clearHover();if(graph.dataset.hover){delete graph.dataset.hover;paint()}};
new ResizeObserver(()=>{
  const r=$('viewport').getBoundingClientRect();
  if(bounds&&(lastFitWidth!==r.width||lastFitHeight!==r.height))fit();
}).observe($('viewport'));
boot().catch(e=>{$('loading').textContent='网络载入失败，请用新版 Edge 或 Chrome 打开。'+e.message;console.error(e)});


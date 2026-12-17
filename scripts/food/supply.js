'use strict';

// The overview and the local graph are two projections of the same matrix indices.
const Supply=(()=>{
  const initial=()=>({mode:'panorama',a:-1,d:'both',filter:'all',page:0});
  const isMap=()=>state.mode==='panorama';
  const active=()=>isMap()||state.mode==='supply';
  const ink='#153e39',blue='#286da3',gold='#bb641d',teal='#137a6c',quiet='#58736c';
  const pairs=new Map(), pins=new Map(), chosen=[], regions=new Set(), counts=new Map();
  const areaOptions=()=>option(-1,'全球 · 所有地区')+countryIds.map(a=>option(a,areaNames[a]+' · '+M.codes[a])).join('');
  const share=e=>X[dst[e]]>0?flow[e]/X[dst[e]]:0;
  const percent=x=>x>0&&x<.0001?'<0.01%':x>0&&x<.001?(x*100).toFixed(3)+'%':(100*x).toFixed(2)+'%';
  const rate=x=>percent(x).replace('<','&lt;');
  const sum=es=>es.reduce((v,e)=>v+flow[e],0);
  const eName=e=>name(src[e]);
  const shareOrder=(e,f)=>share(f)-share(e)||typ(src[e])-typ(src[f]);
  const btn=(label,key,cl='')=>button(label,'s-'+key,cl);
  const bar=(v,c=teal)=>'<div class="s-strip"><i style="width:'+Math.min(100,v*100)+'%;background:'+c+'"></i></div>';
  const tone=r=>r.mass&&r.dep?teal:r.dep?gold:r.mass?blue:'#718795';
  const reason=r=>r.mass&&r.dep?'两项入选':r.dep?'高依赖':r.mass?'大宗':'其他贸易';
  const desc=r=>routeTitle(r)+' · '+eName(r.e)+' '+percent(share(r.e))+' · 共 '+r.es.length+' 种';
  const pathKey=t=>t.e>=0?'e'+t.e:'n'+t.root;
  const pathName=t=>t.e<0?title(t.root):an(src[t.e])+' → '+an(dst[t.e])+' · '+eName(t.e);
  const pairOf=e=>partnerKey(area(src[e]),area(dst[e]));
  let saved, mapRows=[], viewRows=[], selection, data, pinnedEdges, hot, lastZoom, lastPoint, previousTrack, stacked;
  function init(){
    $('fit').insertAdjacentHTML('afterend','<button id="sCenter" data-do="s-center" title="聚焦选中节点" hidden>聚焦</button>');
    $('defs').insertAdjacentHTML('beforeend',[blue,gold,teal].map((color,j)=>'<marker id="s-arrow'+j+'" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10Z" fill="'+color+'"/></marker>').join(''));
    // Rank each directed country pair independently. Exclude head counts only from mass.
    const top=new Map();
    for(const [key,es] of byPair){
      const u=Math.floor(key/192),v=key%192;
      let e=es[0],big=-1,tonnes=0;
      for(const j of es){
        if(shareOrder(j,e)<0)e=j;
        if(!isAnimal(src[j])){
          tonnes+=flow[j];
          if(big<0||flow[j]>flow[big])big=j;
        }
      }
      const r={key,u,v,es,e,big,tonnes,weight:big<0?0:flow[big],ratio:Math.round(share(e)*1e12)};
      pairs.set(key,r);
      if(!top.has(v))top.set(v,[]);
      top.get(v).push(r);
      regions.add(u);regions.add(v);
    }
    for(const list of top.values()){
      const tie=(s,t)=>t.tonnes-s.tonnes||s.u-t.u;
      list.sort((s,t)=>t.weight-s.weight||tie(s,t));
      if(list[0].weight>0)list[0].mass=true;
      list.sort((s,t)=>t.ratio-s.ratio||tie(s,t));
      list[0].dep=true;
      for(const r of list)if(r.mass||r.dep){
        chosen.push(r);
        for(const n of [r.u,r.v])counts.set(n,(counts.get(n)||0)+1);
      }
    }
    chosen.sort((s,t)=>t.weight-s.weight||t.ratio-s.ratio||s.key-t.key);
    if(regions.size!==185||chosen.length!==336)throw Error('全景筛选计数不一致 '+chosen.length);
    $('areaPick').innerHTML=areaOptions();
    $('areaPick').onchange=e=>mapArea(+e.target.value);
    $('mapPick').onchange=e=>navigate({...initial(),filter:e.target.value});
    $('atlas').onclick=home;
    $('panel').addEventListener('mouseover',e=>{
      const tag=e.target.closest('[data-route]');
      if(!isMap())return;
      if(tag&&mapRows.some(r=>r.key===+tag.dataset.route))highlight(null,+tag.dataset.route);
      else clearHover();
    });
    $('panel').addEventListener('mouseleave',()=>{if(active())clearHover()});
    graph.addEventListener('keydown',ev=>{
      const g=ev.target.closest('[data-i],[data-l]');
      if(active()&&g&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();pick(g.dataset)}
    });
  }
  function remember(){
    saved={s:{...state},zoom,tx,ty,width:$('viewport').clientWidth,height:$('viewport').clientHeight};
  }
  function home(){
    if(!live.length)return;
    if(sim)stopLab();
    if(isMap()){navigate(initial());return}
    const old=saved;
    navigate(old?{...old.s}:initial());
    if(old){
      const v=$('viewport');
      zoom=old.zoom;tx=old.tx+(v.clientWidth-old.width)/2;ty=old.ty+(v.clientHeight-old.height)/2;
      transform();
    }
  }
  function mapArea(a,d='both'){
    navigate({...initial(),a,d});
  }
  function newPath(e,root=dst[e]){
    return {e,root,opened:[],limits:{}};
  }
  function open(t,tab=t.e>=0?'goods':'detail',i=t.root){
    if(sim)stopLab();
    navigate({mode:'supply',track:t,tab,focus:i,edge:-1});
  }
  function route(key,e=-1){
    const r=pairs.get(key);
    if(!r)return;
    const t=newPath(e>=0&&r.es.includes(e)?e:r.e);
    open(pins.get(pathKey(t))||t);
  }
  function selectNode(i){
    const t=newPath(-1,i);
    open(pins.get(pathKey(t))||t);
  }
  function searchPairs(q){
    const a=areaKeys.findIndex(words=>words.some(word=>word===q));
    const result=a>=0&&regions.has(a)?[row(areaNames[a],'s-area:'+a,'供应链全景','贸易伙伴')]:[];
    const seen=new Set();
    for(const u of countryIds){
      const prefix=areaKeys[u].find(w=>q.startsWith(w)&&w.length>=2&&w!==q);
      if(!prefix)continue;
      const rest=q.slice(prefix.length).replace(/^(→|至|到|>|出口到)/,'');
      if(!rest)continue;
      for(const v of countryIds){
        if(!areaKeys[v].some(w=>w===rest))continue;
        const r=pairs.get(partnerKey(u,v));
        if(r&&!seen.has(r.key)){
          result.push(row(routeTitle(r),'s-pair:'+r.key,eName(r.e)+' · '+r.es.length+' 种','追踪'));
          seen.add(r.key);
        }
      }
    }
    return result;
  }
  function ui(){
    document.body.classList.toggle('supply',active());
    document.body.classList.toggle('inMap',isMap());
    $('atlas').classList.toggle('active',active());
    $('supplyTools').hidden=!isMap();$('supplyQuick').hidden=!active();
    $('sCenter').hidden=state.mode!=='supply';
    if(!active())return;
    $('explore').classList.remove('active');
    $('country').hidden=$('group').hidden=$('productionQuick').hidden=true;
    $('home').textContent=isMap()?'重置全景':'返回全景';
    $('q').placeholder='搜索国家、产品、工序或贸易方向，如 巴西→中国、中国大豆';
    $('areaPick').value=state.a??-1;$('mapPick').value=state.filter||'all';
    $('mapPick').hidden=state.a>=0;
    $('hint').textContent=isMap()?'点国家查看伙伴 · 放大查看多种商品 · 点箭头进入供应链':'点节点展开分支 · 点边查看数量 · 拖动节点调整位置';
    const quick=(u,v,k)=>{
      const r=pairs.get(partnerKey(u,v)),e=r.es.find(j=>typ(src[j])===k);
      return btn(routeTitle(r)+' · '+M.names[k],'pair:'+r.key+':'+e);
    };
    const code=s=>M.codes.indexOf(s);
    $('supplyQuick').innerHTML=(isMap()?'<b>快速追踪</b>'+quick(code('BRA'),code('CHN'),106)+quick(code('UKR'),code('PRT'),51)+quick(code('CHN'),code('JPN'),104):
      btn('← 地理全景','home','s-crumb')+'<span class="s-div">/</span><b>'+pathName(state.track)+'</b>'+
      btn(pins.has(pathKey(state.track))?'已固定 ✓':'＋ 固定路径','pin','s-pin'))+
      (isMap()&&previousTrack?btn('继续追踪 · '+name(previousTrack.root),'continue','s-pin'):'')+
      (pins.size?btn('已固定 '+pins.size,'pins','s-pins'):'');
  }
  function render(){
    hot=undefined;lastZoom=undefined;positions=new Map();lines=[];boxes=[];
    $('back').disabled=!historyStack.length;
    $('home').disabled=false;
    $('tip').hidden=true;delete graph.dataset.hover;
    if(isMap())mapLayout();else{previousTrack=state.track;topology()}
    graph.setAttribute('aria-label',$('title').textContent);
    paint();fit();inspect();
    if(!isMap()&&zoom<.33)centerFocus();
    if(innerWidth<=820&&!document.body.classList.contains('wide')&&$('supplyQuick').getBoundingClientRect().top<0)
      $('supplyQuick').scrollIntoView({block:'start'});
    if(!isMap()&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
      $('world').animate([{opacity:.65},{opacity:1}],{duration:155});
  }
  function paint(){if(isMap())drawMap();else drawTopology()}
  function centerFocus(){
    const i=state.edge>=0?dst[state.edge]:focus;
    const p=positions.get(i)||positions.get(state.track.root);
    zoom=Math.max(1.12,Math.min(zoom,1.55));
    tx=graph.clientWidth/2-zoom*p.x;ty=graph.clientHeight/2-zoom*p.y;transform();
  }
  function inspect(){
    if(!active())return;
    const panel=$('panel');
    panel.innerHTML=isMap()?mapPanel():chainPanel();
    panel.parentNode.scrollTop=0;
    if($('sFilter'))$('sFilter').oninput=e=>{
      const q=searchKey(e.target.value);
      let seen=0;
      for(const r of panel.querySelectorAll('[data-commodity]')){
        r.hidden=!itemKeys[+r.dataset.commodity].some(w=>w.includes(q));
        if(!r.hidden)seen++;
      }
      $('sNone').hidden=seen!==0;
    };
    if($('partnerPick'))$('partnerPick').onchange=e=>{if(+e.target.value>=0)route(+e.target.value)};
    if($('s-page')){
      const page=$('s-page');
      page.onchange=e=>act('s-page:'+(+e.target.value-1));
      page.closest('.paging').firstChild.disabled=state.page===0;
      page.closest('.paging').lastChild.disabled=state.page+1===+page.max;
    }
  }
  function mapLayout(){
    const {a,d,filter}=state;
    const applies=r=>a<0?filter==='all'||r[filter]:(r.u===a&&d!=='in'||r.v===a&&d!=='out');
    mapRows=chosen.filter(applies);
    if(a>=0){
      // Intensify the chosen country's own incoming and outgoing routes, and offer all other pairs.
      const all=[...pairs.values()].filter(applies);
      const byInterest=(s,t)=>Number(!!(t.mass||t.dep))-Number(!!(s.mass||s.dep))||t.weight-s.weight||t.ratio-s.ratio;
      viewRows=all.sort(byInterest);
      mapRows=viewRows.slice(0,Math.max(16,mapRows.length));
    }else viewRows=mapRows;
    const ids=new Set(a<0?regions:mapRows.flatMap(r=>[r.u,r.v]));
    if(a>=0)ids.add(a);
    const rr=u=>u===a?10:Math.min(9,3.5+Math.sqrt(counts.get(u)||1)*.85);
    const ordered=[...ids].sort((u,v)=>rr(v)-rr(u)||u-v);
    const placed=[];
    for(const u of ordered){
      const [ox,oy]=M.xy[u]||[121,506],r=rr(u);
      let x=ox,y=oy;
      for(let j=1;j<420&&placed.some(p=>(x-p.x)**2+(y-p.y)**2<(r+p.r+1.5)**2);j++){
        x=ox+Math.cos(j*2.4)*2.6*Math.sqrt(j);y=oy+Math.sin(j*2.4)*2.6*Math.sqrt(j);
      }
      positions.set(u,{x,y,ox,oy,r});placed.push(positions.get(u));
    }
    bounds=[-10,0,1100,550];
    $('title').textContent=a<0?'全球供应链':areaNames[a]+' · 贸易伙伴';
    $('counts').textContent=positions.size+' 个地区 · '+mapRows.length+(a>=0?' / '+viewRows.length:'')+' 条连线';
    const key=[[blue,'大宗贸易'],[gold,'高依赖'],[teal,'两项入选']];
    if(a>=0)key.push([tone({}),'其他贸易']);
    $('legend').innerHTML=key.map(([c,m])=>'<span><i class="s-line" style="--c:'+c+'"></i>'+m+'</span>').join('')+
      '<span>箭头指向进口地</span><span class="s-end">供应占比 = 贸易量 ÷ 进口地同种商品初始可用量</span>';
  }

  // Keep long arcs apart, including flows in opposite directions on the same pair.
  function arc(r,j){
    const p=positions.get(r.u),q=positions.get(r.v),dx=q.x-p.x,dy=q.y-p.y,d=Math.hypot(dx,dy)||1;
    const bow=Math.min(146,Math.max(14,d*(.16+((r.u*7+r.v)%9)*.024)));
    const mx=(p.x+q.x)/2+dy*bow/d,my=Math.max(1,Math.min(528,(p.y+q.y)/2-dx*bow/d));
    const at=t=>({x:p.x*(1-t)**2+2*mx*t*(1-t)+q.x*t*t,y:p.y*(1-t)**2+2*my*t*(1-t)+q.y*t*t});
    const t=d<46?.5:.70+(j%3)*.045,{x,y}=at(t);
    const angle=Math.atan2((my-p.y)*(1-t)+(q.y-my)*t,(mx-p.x)*(1-t)+(q.x-mx)*t)*180/Math.PI;
    r.at=at;
    const major=j<5||state.a>=0,weight=major?2.55:r.mass?1.4:1.15;
    const o=major?.9:r.mass?.27:.25;
    const path='M'+p.x+' '+p.y+'Q'+mx+' '+my+' '+q.x+' '+q.y;
    return '<g data-l="'+j+'" data-pair="'+r.key+'" class="s-arc" opacity="'+o+'" data-alpha="'+o+'" cursor="pointer" aria-label="'+desc(r)+'"><path d="'+path+'" stroke="transparent" fill="none" stroke-width="8"/><path d="'+path+'" stroke="'+tone(r)+'" fill="none" stroke-width="'+weight+'"/><path d="M-6 -4L5 0L-6 4L-3 0Z" transform="translate('+x+' '+y+') rotate('+angle+') scale('+(major?1.2:.83)+')" fill="'+tone(r)+'"/></g>';
  }
  function drawMap(){
    let map='<rect x="-20" y="-12" width="1120" height="572" fill="#eef5f6"/>';
    for(let x=0;x<1081;x+=90)map+='<path d="M'+x+' 10v507" stroke="#dae7e9" stroke-dasharray="3 6"/>';
    for(let j=-60;j<=60;j+=30)map+='<path d="M0 '+(28+(86-j)*3.35)+'h1080" stroke="#dae7e9" stroke-dasharray="3 6"/>';
    map+='<path d="'+M.land+'" fill="#cddfd4" fill-rule="evenodd" stroke="#abc9bb" stroke-width=".8"/>';
    let marks='',leaders='';
    for(const [u,p] of positions){
      if(Math.hypot(p.x-p.ox,p.y-p.oy)>p.r+2)leaders+='<path d="M'+p.ox+' '+p.oy+'L'+p.x+' '+p.y+'" stroke="#829992" fill="none" stroke-width=".9"/>';
      marks+='<g class="s-country" data-i="'+u+'" transform="translate('+p.x+' '+p.y+')" cursor="pointer" aria-label="'+areaNames[u]+'">'+
        (u===state.a?circle(p.r+5,'#ffffff',ink,2):'')+circle(p.r,u===state.a?'#bf6325':'#166653','#fff',1.45)+circle(p.r*.3,'#e9fff8')+'</g>';
    }
    $('world').innerHTML=map+leaders+mapRows.map(arc).reverse().join('')+marks+'<g id="s-labels"></g>';
  }
  function labels(){
    const box=$('s-labels');
    if(!box)return;
    const vw=graph.clientWidth,vh=graph.clientHeight;
    const fitted=Math.min((vw-14)/1100,(vh-12)/550);
    const level=zoom/fitted,multi=level>1.67;
    const f=Math.min(2.4,Math.max(.07,1/Math.max(.1,zoom)));
    const rects=[],places=[...positions],a=state.a;
    const permit=(x,y,w,h,skip=-1)=>{
      if(x-w/2<0||x+w/2>1080||y-h/2<0||y+h/2>550||
        (x-w/2)*zoom+tx<4||(x+w/2)*zoom+tx>vw-4||(y-h/2)*zoom+ty<4||(y+h/2)*zoom+ty>vh-4)return false;
      if(rects.some(p=>Math.abs(x-p.x)<(w+p.w)/2+3*f&&Math.abs(y-p.y)<(h+p.h)/2+3*f))return false;
      if(places.some(([u,p])=>u!==skip&&Math.abs(x-p.x)<w/2+p.r&&Math.abs(y-p.y)<h/2+p.r))return false;
      rects.push({x,y,w,h});return true;
    };
    let content='',leaders='';
    const ids=[...new Set([a,M.codes.indexOf('ROW'),...mapRows.slice(0,7).flatMap(r=>[r.u,r.v]),...places.map(p=>p[0])])];
    let n=0;
    function placeName(u){
      const pt=positions.get(u);if(!pt)return;
      const {x,y,r}=pt,label=areaNames[u]+(!M.xy[u]?'（无坐标）':''),w=(label.length*14+5)*f,h=17*f;
      const nw=r+w/2+3*f,nh=r+h/2+3*f;
      for(const [dx,dy] of [[0,-nh],[0,nh],[nw,0],[-nw,0],[nw,nh],[-nw,nh],[nw,-nh],[-nw,-nh]]){
        if(!permit(x+dx,y+dy,w,h,u))continue;
        content+='<g data-i="'+u+'" cursor="pointer" transform="translate('+(x+dx)+' '+(y+dy)+') scale('+f+')">'+text(0,5,label,14,ink,650)+'</g>';n++;break;
      }
    }
    ids.slice(0,7).forEach(placeName);
    // Callouts identify both ends of the route. At a closer scale the rows are clickable commodities.
    let used=0;
    const max=vw<520?2:vw<830?4:6;
    const order=mapRows.map((r,j)=>j);
    const dep=order.find(j=>mapRows[j].dep&&!mapRows[j].mass);
    if(dep>1)order.splice(1,0,...order.splice(dep,1));
    for(const j of order){
      if(used>=max)break;
      const r=mapRows[j],goods=multi?r.es.slice().sort(shareOrder).slice(0,level>3.5?5:3):[r.e];
      const width=Math.max(132,routeTitle(r).length*12+18,...goods.map(e=>eName(e).length*13+77)),height=24+20*goods.length;
      const w=width*f,h=height*f,c=tone(r);
      const attempts=[.48,.35,.61,.24,.77,.14,.86].map(r.at);
      let placed=false;
      for(const shift of [0,-44,44,-72,72,-95,95,-125,125]){
        if(placed)break;
        for(const p of attempts){
          const x=p.x,y=p.y+shift*f;
          if(!permit(x,y,w,h))continue;
          const attr=' data-l="'+j+'" data-pair-label="'+r.key+'" cursor="pointer"';
          if(shift)leaders+='<g'+attr+'><path d="M'+x+' '+y+'L'+p.x+' '+p.y+'" stroke="'+c+'" stroke-width="'+f+'"/><circle cx="'+p.x+'" cy="'+p.y+'" r="'+(3.3*f)+'" fill="'+c+'" stroke="#fff" stroke-width="'+f+'"/></g>';
          content+='<g'+attr+' transform="translate('+(x-w/2)+','+(y-h/2)+') scale('+f+')"><rect width="'+width+'" height="'+height+'" rx="7" fill="#fffffd" stroke="'+c+'"/><text x="10" y="16" font-size="12" font-weight="600" fill="'+c+'">'+routeTitle(r)+'</text>';
          goods.forEach((e,k)=>{
            content+='<g data-l="'+j+'" data-good="'+e+'" transform="translate(0 '+(20+k*20)+')"><rect x="3" width="'+(width-6)+'" height="20" rx="4" fill="transparent"/><text x="10" y="15" fill="'+ink+'" font-size="13" font-weight="600">'+eName(e)+'</text><text x="'+(width-10)+'" y="15" text-anchor="end" font-size="13" font-weight="600" fill="'+ink+'">'+rate(share(e))+'</text></g>';
          });
          content+='</g>';used++;placed=true;break;
        }
      }
    }
    for(const u of ids.slice(7)){if(n>=Math.min(65,18/f**1.5))break;placeName(u)}
    box.innerHTML=leaders+content;
  }
  function rescale(){
    if(!isMap()||!bounds)return;
    if(!lastZoom||Math.abs(Math.log(lastZoom/zoom))>.06||Math.hypot(tx-lastPoint[0],ty-lastPoint[1])>45){
      lastZoom=zoom;lastPoint=[tx,ty];clearHover();labels();
    }
  }
  function highlight(i,key){
    const next=i!=null?'i'+i:'k'+key;
    if(hot===next)return;
    hot=next;
    const include=new Set(i!=null?[i]:[]);
    for(const g of $('world').querySelectorAll('.s-arc')){
      const r=mapRows[+g.dataset.l],on=i!=null?r.u===i||r.v===i:r.key===key;
      if(on){include.add(r.u);include.add(r.v)}
      g.style.opacity=on?'1':'.055';
      g.children[1].style.strokeWidth=on?'3.6':'';
    }
    for(const g of $('world').querySelectorAll('[data-i]'))g.style.opacity=include.has(+g.dataset.i)?'1':'.21';
    for(const g of $('world').querySelectorAll('[data-pair-label]')){
      const r=mapRows[+g.dataset.l];
      g.style.opacity=(i!=null?r.u===i||r.v===i:r.key===key)?'1':'.12';
    }
  }
  function clearHover(){
    $('tip').hidden=true;
    if(hot===undefined)return;
    hot=undefined;
    $('world').querySelectorAll('[style]').forEach(g=>{g.style.opacity='';g.style.strokeWidth=''});
  }
  function hover(e,s){
    if(!s){clearHover();return}
    const {i,l}=s.dataset;
    if(isMap()){
      if(i!=null){highlight(+i);tip(e,areaNames[i]+' · 点击查看该地区全部贸易伙伴')}
      else{
        const r=mapRows[+l];if(!r)return;
        const e0=s.dataset.good;
        highlight(null,r.key);tip(e,desc(e0==null?r:{...r,e:+e0})+' · '+reason(r));
      }
    }else if(i!=null)tip(e,title(+i)+' · '+id(+i)+' · 点击展开');
    else{
      const j=lines[+l].e;
      tip(e,title(src[j])+' → '+title(dst[j])+' · '+qty(kind[j]===1?src[j]:dst[j],flow[j])+(kind[j]===0?' · 直接供应占比 '+percent(share(j)):''));
    }
  }
  function pick(d){
    clearHover();
    if(d.i==null&&d.l==null)return;
    if(isMap()){
      if(d.i!=null)mapArea(+d.i);
      else route(mapRows[+d.l].key,d.good==null?-1:+d.good);
    }else if(d.i!=null)expand(+d.i);
    else{
      details(lines[+d.l].e);
      if(innerWidth<=820&&!document.body.classList.contains('wide'))$('panel').scrollIntoView({block:'start'});
    }
  }
  function paging(length){
    const max=Math.ceil(length/12);
    if(max<=1)return '';
    return '<div class="spread paging">'+btn('上一页','page:'+(state.page-1))+'<label><input aria-label="全景列表页码" type="number" min="1" max="'+max+'" value="'+(state.page+1)+'" id="s-page"> / '+max+'</label>'+btn('下一页','page:'+(state.page+1))+'</div>';
  }
  function mapPanel(){
    if(state.tab==='pins')return pinList();
    const {a,d,page}=state;
    const region=a>=0;
    let h=region?'<div class="spread"><div class="kicker">地区追踪</div>'+btn('清除筛选','area:-1','link')+'</div><h2>'+areaNames[a]+'</h2>'+
      '<div class="tabs">'+[['both','全部'],['in','进口来源'],['out','出口去向']].map(([k,l])=>btn(l,'dir:'+k,d===k?'sel':'')).join('')+'</div>':
      '<div class="kicker">全球贸易与生产　/　2013</div><h2>从贸易追踪生产</h2>'+
      '<p>每个进口地选取单品吨数最大和直接供应占比最高的来源。点击线路，查看商品如何进入当地生产。</p>';
    if(region){
      h+='<select id="partnerPick" aria-label="查找该地区的全部贸易伙伴" class="block">'+option(-1,'查找伙伴 · '+viewRows.length+' 个方向')+viewRows.slice().sort((r,s)=>areaNames[r.u===a?r.v:r.u].localeCompare(areaNames[s.u===a?s.v:s.u],'zh')).map(r=>option(r.key,areaNames[r.u===a?r.v:r.u]+(r.u===a?' · 出口至':' · 进口自'))).join('')+'</select>';
      h+='<p>地图显示 '+mapRows.length+' 条。列表包含该方向全部伙伴。</p>';
    }
    h+='<div class="spread"><h3>'+(region?'全部贸易关系':'全景连线')+' · '+viewRows.length+'</h3>'+btn('明细 CSV ↓','csv','link')+'</div>';
    h+='<small>代表商品按直接供应占比选取</small>'+paging(viewRows.length);
    for(const r of viewRows.slice(page*12,page*12+12)){
      h+='<button class="s-route" data-route="'+r.key+'" data-do="s-pair:'+r.key+'"><span class="spread"><b>'+routeTitle(r)+'</b><small style="color:'+tone(r)+'">'+reason(r)+'</small></span>'+
        '<span class="spread"><span>'+eName(r.e)+' · 共 '+r.es.length+' 种</span><strong>'+rate(share(r.e))+'</strong></span>'+bar(share(r.e),tone(r))+'</button>';
    }
    return h+(viewRows.length?'':'<p>此方向没有正流量贸易。</p>');
  }

  // Never mix trade coverage, input mass shares and the destination's baseline share.
  const titles={in:'进口来源',out:'出口去向',source:'国内生产来源',use:'国内生产用途',input:'生产投入',output:'全部产出'};
  function groupsAt(i){
    if(i>=N)return {input:ins[i],output:outs[i]};
    return {
      in:ins[i].filter(e=>!kind[e]),out:outs[i].filter(e=>!kind[e]),
      source:ins[i].filter(e=>kind[e]),use:outs[i].filter(e=>kind[e])
    };
  }
  function cut(es,all=false){
    if(all)return es.length;
    const target=sum(es)*.9;
    let v=0,n=0;
    while(n<es.length&&n<8&&v<target)v+=flow[es[n++]];
    return n;
  }
  function pathData(t){
    const edges=new Set(),nodes=new Set([t.root]),autoUses=new Set();
    function take(e){edges.add(e);nodes.add(src[e]);nodes.add(dst[e])}
    function group(i,k,es){
      const field=i+'-'+k;
      const limit=t.limits[field]??cut(es,k==='output');
      for(const e of es.slice(0,limit)){
        take(e);
        if(k==='use'&&t.limits[field]===undefined)autoUses.add(e);
      }
    }
    function full(i){
      for(const [k,es] of Object.entries(groupsAt(i)))group(i,k,es);
    }
    if(t.e>=0){
      take(t.e);
      // An arrow opens the import corridor. Outgoing raw-product trade is an independent expansion.
      const i=t.root,g=groupsAt(i);
      group(i,'in',g.in);group(i,'source',g.source);group(i,'use',g.use);
      const u=src[t.e];
      group(u,'source',groupsAt(u).source);
    }else full(t.root);
    t.opened.forEach(full);
    for(const [key,num] of Object.entries(t.limits)){
      const [n,k]=key.split('-');
      if(num)group(+n,k,groupsAt(+n)[k]);
    }
    // A process is always represented with its complete set of co-products.
    for(const i of nodes)if(i>=N)for(const e of outs[i])take(e);
    // Reconcile the two different rankings of the same input. If the input was only
    // auto-suggested by a product and the user now asks for the process's leading inputs,
    // drop it only if a different path still connects that product to the process.
    for(const e of autoUses){
      const i=dst[e];
      if(!t.opened.includes(i)&&i!==t.root)continue;
      if(ins[i].indexOf(e)<(t.limits[i+'-input']??cut(ins[i])))continue;
      const seen=new Set([src[e]]);
      for(const j of seen)for(const f of outs[j])if(f!==e&&edges.has(f))seen.add(dst[f]);
      if(seen.has(i))edges.delete(e);
    }
    return {nodes,edges};
  }
  function merge(){
    selection=pathData(state.track);
    pinnedEdges=new Set();
    data={nodes:new Set(selection.nodes),edges:new Set(selection.edges)};
    for(const [key,t] of pins){
      if(key===pathKey(state.track))continue;
      const layer=pathData(t);
      layer.nodes.forEach(i=>data.nodes.add(i));
      layer.edges.forEach(e=>{data.edges.add(e);if(!selection.edges.has(e))pinnedEdges.add(e)});
    }
    data.edges.forEach(line);
  }
  function update(t,i=focus,tab='detail'){
    if(pins.has(pathKey(t)))pins.set(pathKey(t),t);
    open(t,tab,i);
  }
  function expand(i){
    const t=state.track;
    if(t.opened.includes(i)||t.e<0&&t.root===i){
      focus=i;state.tab='detail';state.edge=-1;paint();inspect();return;
    }
    update({...t,opened:[...t.opened,i]},i);
  }
  function details(e){
    state.edge=e;state.tab='detail';focus=-1;paint();inspect();
  }
  function setGroup(i,k,n){
    const t=state.track,field=i+'-'+k;
    const limits={...t.limits,[field]:n};
    if(n<0)delete limits[field];
    update({...t,limits},i);
    const block=$('panel').querySelector('[data-branch="'+k+'"]');
    if(block&&innerWidth>820)block.scrollIntoView({block:'nearest'});
  }
  function pin(t){
    const key=pathKey(t),old=$('panel').parentNode.scrollTop;
    if(pins.has(key))pins.delete(key);else pins.set(key,t);
    ui();
    if(!isMap()){
      const oldPositions=positions,prev=lines.map(l=>l.e).join(',');
      positions=new Map();lines=[];boxes=[];topology();
      const same=prev===lines.map(l=>l.e).join(',');
      if(same)positions=oldPositions;
      if(!positions.has(focus)&&!data.edges.has(state.edge)){focus=state.track.root;state.edge=-1}
      paint();if(!same)fit();
    }
    inspect();$('panel').parentNode.scrollTop=old;
  }
  function pinList(){
    return '<div class="spread"><div class="kicker">路径对比 · '+pins.size+'</div>'+btn('返回','tab:'+(isMap()?'routes':state.track.e>=0?'goods':'detail'),'link')+'</div><h2>已固定路径</h2>'+
      (pins.size?'<p>选择一条路径继续探索。虚线显示其他固定路径的独有连线。取消固定不会删除当前商品。</p>':'<p>选择一条贸易线后，点击「固定路径」即可叠加比较。</p>')+
      [...pins].map(([k,t])=>'<div class="s-pinrow">'+btn(pathName(t),'recall:'+k,'s-rowname')+btn('取消固定','remove:'+k,'link')+'</div>').join('');
  }
  // Build a layered graph. Country groups are placed first, then each local production DAG.
  // A back edge is retained in the drawing but skipped when assigning ranks.
  function tiers(ids,arcs,preferred){
    const out=new Map(ids.map(i=>[i,[]])),level=new Map(ids.map(i=>[i,0]));
    for(const [i,j] of arcs)if(i!==j)out.get(i).push(j);
    const order=[],vis=new Set(),stack=new Set(),forward=new Map();
    function walk(i){
      if(vis.has(i))return;
      vis.add(i);stack.add(i);
      const children=out.get(i).filter(j=>!stack.has(j));
      forward.set(i,children);
      children.forEach(walk);
      stack.delete(i);order.push(i);
    }
    if(out.has(preferred))walk(preferred);
    ids.forEach(walk);
    for(const i of order.reverse())for(const j of forward.get(i))
      level.set(j,Math.max(level.get(j),level.get(i)+1));
    // Short branches feeding a late production step sit beside it, not at the far left.
    for(const i of order.slice().reverse()){
      const children=forward.get(i);
      if(children.length&&level.get(i)===0&&i!==preferred)
        level.set(i,Math.min(...children.map(j=>level.get(j)))-1);
    }
    const cols=[];
    for(const i of ids)(cols[level.get(i)]??=[]).push(i);
    return cols.filter(Boolean);
  }
  function topology(){
    merge();
    const t=state.track,origin=t.e>=0?src[t.e]:t.root,main=area(t.root);
    const zones=new Map(),cross=[],buyers=new Set(),sellers=new Set();
    for(const i of data.nodes){
      const a=area(i);
      if(!zones.has(a))zones.set(a,{a,ids:[],arcs:[],points:new Map()});
      zones.get(a).ids.push(i);
    }
    for(const {u,v,k} of lines){
      if(k)zones.get(area(u)).arcs.push([u,v]);
      else{cross.push([area(u),area(v)]);buyers.add(v);sellers.add(u)}
    }
    for(const z of zones.values()){
      const cols=tiers(z.ids,z.arcs,z.a===main?t.root:origin);
      // Move a domestic supplier out of the corridor used by incoming international links.
      if(cols.length>=2&&cols[0].length===1&&cols[1].length===1){
        const p=cols[0][0],i=cols[1][0];
        if(p>=N&&buyers.has(i)&&z.arcs.some(([u,v])=>u===p&&v===i)){
          cols.shift();cols[0].push(p);
        }
      }
      const dense=cols.some(col=>col.length>4)||zones.size>4;
      const rowHeight=dense?75:84;
      const heights=cols.map(col=>col.reduce((sum,i)=>sum+(i<N&&name(i).length>3?88:rowHeight),0));
      const baseHeight=Math.max(...heights);
      const ceiling=cols.slice(1).some(col=>col.some(i=>buyers.has(i)))?43:0;
      const floor=cols.slice(0,-1).some(col=>col.some(i=>sellers.has(i)))?44:0;
      z.h=baseHeight+22+ceiling+floor;z.w=cols.length*148+8;
      cols.forEach((col,c)=>{
        let y=22+ceiling+(baseHeight-heights[c])/2;
        for(const i of col){
          const long=i<N&&name(i).length>3;
          const h=long?88:rowHeight;
          z.points.set(i,{x:c*148+78,y:y+h/2-(long?8:0)});
          y+=h;
        }
      });
    }
    // For a bidirectional pair, give the main product's import side the left-hand column.
    const sources=new Set(cross.filter(([u,v])=>v===main).map(([u])=>u));
    const levels=tiers([...zones.keys()],cross.filter(([u,v])=>u!==main||!sources.has(v)),area(origin));
    let x=8;
    for(const col of levels){
      // Put the selected exporter near the middle of the source column.
      if(col.length>2&&col.includes(area(origin))&&t.e>=0){
        col.splice(col.indexOf(area(origin)),1);col.splice(Math.floor(col.length/2),0,area(origin));
      }
      const width=Math.max(...col.map(a=>zones.get(a).w));
      const heights=col.reduce((h,a)=>h+zones.get(a).h+10,0)-10;
      let y=-heights/2;
      for(const a of col){
        const z=zones.get(a),px=x+(col===levels[0]?width-z.w:0);
        for(const [i,p] of z.points)add(i,p.x+px,p.y+y);
        boxes.push({a,x:px,y,w:z.w,h:z.h,main:a===main,ids:z.ids});
        y+=z.h+10;
      }
      x+=width+146;
    }
    const height=Math.max(...boxes.map(z=>Math.abs(z.y)));
    bounds=[-8,-height-18,x-146+24,height*2+36];
    // On narrow touchscreens stack a simple fan of suppliers above the importing country.
    stacked=graph.clientWidth<580&&levels.length===2&&levels[1].length===1&&
      levels[1][0]===main&&levels[0].length<=4&&cross.every(([,v])=>v===main)&&
      levels[0].every(a=>zones.get(a).ids.length===1||
        (zones.get(a).ids.length===2&&zones.get(a).arcs.length===1));
    if(stacked){
      const top=levels[0],z=zones.get(main),w=Math.max(z.w,top.length*144);
      const header=top.some(a=>zones.get(a).ids.length===2)?184:112;
      const height=header+88+z.h,start=-height/2;
      boxes=[];
      top.forEach((a,j)=>{
        const source=zones.get(a),cx=(j+.5)*w/top.length;
        const h=source.ids.length===1?112:header;
        boxes.push({a,x:cx-68,y:start+header-h,w:136,h,main:false,ids:source.ids});
        for(const i of source.ids)add(i,cx,start+header-(i<N?50:124));
      });
      const px=(w-z.w)/2,py=start+header+88;
      for(const [i,p] of z.points)add(i,p.x+px,p.y+py);
      boxes.push({a:main,x:px,y:py,w:z.w,h:z.h,main:true,ids:z.ids});
      bounds=[-8,start-12,w+16,height+24];
    }
    $('title').textContent=t.e>=0?routeTitle(pairs.get(pairOf(t.e)))+' · '+name(t.root):title(t.root);
    $('counts').textContent=zones.size+' 个地区 · '+positions.size+' 个节点 · '+lines.length+' 条边';
    $('legend').innerHTML='<span><i style="--c:#198069"></i>产品</span><span><i class="s-box" style="--c:#cc7732"></i>生产过程</span>'+
      '<span><i class="s-line" style="--c:'+blue+'"></i>贸易 · 直接供应占比</span><span><i class="s-line" style="--c:'+gold+'"></i>投入</span><span><i class="s-line" style="--c:'+teal+'"></i>产出</span>'+
      (pinnedEdges.size?'<span>┄ 其他固定路径</span>':'');
  }
  function drawTopology(){
    const t=state.track;
    let zones='',paths='',labels='',nodes='';
    for(const z of boxes){
      const c=z.main?'#e6f2e9':'#f5f8f5';
      zones+='<g><rect x="'+z.x+'" y="'+z.y+'" width="'+z.w+'" height="'+z.h+'" rx="18" fill="'+c+'" stroke="'+(z.main?'#93bea4':'#cddcd4')+'" stroke-width="1.25"/>'+
        '<text x="'+(stacked&&z.main?z.x+z.w-13:z.x+13)+'" text-anchor="'+(stacked&&z.main?'end':'start')+'" y="'+(z.y+21)+'" font-size="'+(areaNames[z.a].length>9?11:15)+'" font-weight="600" fill="'+(z.main?'#18644f':quiet)+'">'+areaNames[z.a]+'</text></g>';
    }
    const labelBoxes=[],zoneOf=new Map(boxes.map(z=>[z.a,z]));
    for(const [n,l] of lines.entries()){
      const {u,v,e,k}=l,p=positions.get(u),q=positions.get(v),dx=q.x-p.x,dy=q.y-p.y;
      const back=dx<0,vertical=Math.abs(dx)<40,sign=back?-1:1;
      const selected=state.edge===e,baseLine=e===t.e,on=selected||baseLine;
      const color=k===0?blue:k===1?gold:teal;
      const gap=i=>i<N?25:49;
      let x=p.x+sign*gap(u),y=p.y,a=q.x-sign*(gap(v)+3),b=q.y;
      let path,midX=(x+a)/2,midY=(y+b)/2;
      const targetZone=zoneOf.get(area(v)),sourceZone=zoneOf.get(area(u));
      let slope=(b-y)*1.35/Math.max(1,Math.abs(a-x));
      if(stacked&&!k){
        x=p.x;y=p.y+(name(u).length>3?48:26);a=q.x;b=q.y-28;
        const trackY=sourceZone.y+sourceZone.h+56;
        midX=x;midY=sourceZone.y+sourceZone.h+39;slope=0;
        path='M'+x+' '+y+' V'+(trackY-28)+' C'+x+' '+(trackY+32)+' '+a+' '+(b-67)+' '+a+' '+b;
      }else if(!k&&!back&&sourceZone.x+sourceZone.w-p.x>145){
        // Keep onward exports of unprocessed goods separate from domestic transformation.
        const lane=sourceZone.y+sourceZone.h-13-(n%5)*6,exit=sourceZone.x+sourceZone.w+24;
        midX=(exit+a)/2;midY=(lane+b)/2;slope=(b-lane)*1.35/Math.max(1,a-exit);
        path='M'+x+' '+y+' Q'+(x+33)+' '+y+' '+(x+33)+' '+(y+32)+' V'+(lane-25)+
          ' Q'+(x+33)+' '+lane+' '+(x+57)+' '+lane+' H'+exit+' C'+midX+' '+lane+' '+midX+' '+b+' '+a+' '+b;
      }else if(vertical&&Math.abs(dy)<116&&k&&Math.abs(dx)<4){
        const dir=dy>0?1:-1;
        y+=dir*(u<N?24:22);b-=dir*(v<N?27:25);
        path='M'+p.x+' '+y+'L'+q.x+' '+b;
      }else if(vertical){
        const side=p.x>bounds[2]/2?1:-1;
        x=p.x+side*gap(u);a=q.x+side*(gap(v)+3);
        const far=x+side*61;
        path='M'+x+' '+y+'C'+far+' '+y+' '+far+' '+b+' '+a+' '+b;
        midX=far;
      }else if(!k&&!back&&q.x-targetZone.x>145){
        // Imports of a processed good enter along the top of the domestic production block.
        const lane=targetZone.y+33+(n%4)*7,entry=targetZone.x-28;
        midX=(x+entry)/2;midY=(y+lane)/2;slope=(lane-y)*1.35/Math.max(1,entry-x);
        path='M'+x+' '+y+' C'+midX+' '+y+' '+midX+' '+lane+' '+entry+' '+lane+
          ' H'+(q.x-36)+' Q'+q.x+' '+lane+' '+q.x+' '+(b-27);
      }else if(back||Math.abs(dx)>322&&Math.abs(dy)<50){
        const side=back?1:-1;
        x=p.x+sign*12;a=q.x-sign*12;
        y+=side*(u<N?21:22);b+=side*25;
        midY=(y+b)/2+side*24;
        path='M'+x+' '+y+'Q'+midX+' '+(midY+side*24)+' '+a+' '+b;
      }else{
        path='M'+x+' '+y+' C'+midX+' '+y+' '+midX+' '+b+' '+a+' '+b;
      }
      const faded=pinnedEdges.has(e);
      paths+='<g data-l="'+n+'" data-edge="'+e+'" cursor="pointer" opacity="'+(faded?.69:1)+'" aria-label="'+title(u)+' → '+title(v)+'"><path d="'+path+'" stroke="transparent" stroke-width="13" fill="none"/><path d="'+path+'" fill="none" stroke="'+color+'" stroke-width="'+(selected?4.2:baseLine?3.3:2.1)+'" '+(faded?'stroke-dasharray="7 4"':'')+' marker-end="url(#s-arrow'+(k>1?2:k)+')"/></g>';
      if(!k&&(!vertical||stacked)){
        const label=rate(share(e)),w=percent(share(e)).length*8.3+8;
        for(const offset of [0,-48,48,-85,85]){
          const xLabel=midX+offset,yLabel=midY-11+offset*slope;
          if(Math.abs(yLabel)>bounds[3]/2-11||xLabel<35||xLabel>bounds[2]-35)continue;
          if(labelBoxes.some(r=>Math.abs(r.x-xLabel)<w&&Math.abs(r.y-yLabel)<22)||
             [...positions.values()].some(pt=>Math.abs(pt.x-xLabel)<w/2+42&&Math.abs(pt.y-yLabel)<32))continue;
          labels+='<g data-l="'+n+'" cursor="pointer">'+text(xLabel,yLabel+4,label,15,blue,on?700:600)+'</g>';
          labelBoxes.push({x:xLabel,y:yLabel});break;
        }
      }
    }
    for(const [i,p] of positions){
      const prod=i<N,sel=i===focus,label=name(i),strong=i===t.root||i===src[t.e];
      const hue=prod?teal:gold;
      const chosenNode=sel||strong;
      nodes+='<g class="s-vertex" transform="translate('+p.x+','+p.y+')" data-i="'+i+'" tabindex="0" role="button" aria-label="'+title(i)+'" cursor="pointer">';
      if(sel)nodes+=prod?circle(29,'none','#1d8172',1.4):'<rect x="-52" y="-27" width="104" height="54" rx="10" stroke="'+gold+'" fill="none"/>';
      if(prod)nodes+=circle(23,chosenNode?'#c6ead9':'#fffefa',hue,chosenNode?2.5:1.7);
      else nodes+='<rect x="-47" y="-21" width="94" height="42" rx="7" fill="#ffedd3" stroke="'+hue+'" stroke-width="1.6"/>';
      const outside=prod&&label.length>3;
      if(outside){
        nodes+='<path d="M0 9V-4M0 3Q-13 4 -12 -8Q0 -8 0 3M1 -1Q1 -12 12 -12Q12 0 1 -1" stroke="'+teal+'" fill="'+teal+'"/>';
        nodes+=text(0,42,label,label.length>9?11:14,ink);
      }else{
        const chunks=!prod&&label.length>6?[label.slice(0,Math.ceil(label.length/2)),label.slice(Math.ceil(label.length/2))]:[label];
        chunks.forEach((s,j)=>{nodes+='<text text-anchor="middle" y="'+(chunks.length===1?5:-3+j*16)+'" fill="'+ink+'" font-size="'+(prod&&s.length===3||s.length>5?12:15)+'" font-weight="600">'+s+'</text>'});
      }
      nodes+='</g>';
    }
    $('world').innerHTML=zones+paths+labels+nodes;
  }

  function commodityList(){
    const t=state.track,r=pairs.get(pairOf(t.e)),rev=pairs.get(partnerKey(r.v,r.u));
    const suppliers=groupsAt(t.root).in.filter(e=>data.edges.has(e)),amount=sum(suppliers);
    const fixedOther=[...pins.values()].some(p=>p.e>=0&&p.root!==t.root);
    const reasonText=r.mass&&r.big!==r.e?'大宗入选商品为'+eName(r.big)+'，标签取直接供应占比最高的商品。':'';
    let h='<div class="spread"><div class="kicker">双边商品 · '+r.es.length+' 种</div>'+
      (rev?btn('反向 '+rev.es.length+' 种 ⇄','pair:'+rev.key,'link'):'<small>反向无记录</small>')+'</div>'+
      '<h2>'+routeTitle(r)+'</h2><p>按各商品占'+areaNames[r.v]+'同种商品初始可用量的比例排序。'+reasonText+'</p>'+
      '<div class="s-current"><div class="spread"><b>'+eName(t.e)+'</b>'+btn('查看来源与用途 →','detail:'+t.root,'link')+'</div>'+
      '<div class="spread"><span>'+qty(src[t.e],flow[t.e])+'</span><b>'+rate(share(t.e))+'</b></div>'+
      bar(share(t.e))+'<small>占该商品进口量 '+rate(flow[t.e]/imports[t.root])+'</small>'+
      '<div class="s-sources">'+suppliers.length+' 个可见来源覆盖进口量的 <b>'+rate(amount/imports[t.root])+'</b>，占初始可用量的 <b>'+rate(amount/X[t.root])+'</b>。</div></div>'+
      (fixedOther?'<div class="s-notice">各商品的分母不同，供应占比不能相加。</div>':'')+
      '<input id="sFilter" type="search" aria-label="筛选双边商品" placeholder="在 '+r.es.length+' 种商品中查找">'+
      '<div class="s-products">';
    for(const e of r.es.slice().sort(shareOrder)){
      const fixed=pins.has('e'+e);
      h+='<div data-commodity="'+typ(src[e])+'" class="s-product '+(e===t.e?'s-active':'')+'">'+
        '<button class="s-rowname" data-do="s-good:'+e+'" aria-pressed="'+(e===t.e)+'"><span class="spread"><b>'+eName(e)+'</b><strong>'+rate(share(e))+'</strong></span><small>'+qty(src[e],flow[e])+'</small></button>'+
        '<button class="s-toggle" aria-pressed="'+fixed+'" aria-label="'+(fixed?'取消固定':'固定')+eName(e)+'" data-do="s-pin:'+e+'">'+(fixed?'已固定':'固定')+'</button></div>';
    }
    return h+'</div><p id="sNone" hidden>此方向没有匹配的商品。</p>'+btn('查看这条线路的进出口份额','legacy:'+t.e,'block');
  }
  function branch(i,k,es){
    const n=es.length;
    if(!n)return '';
    const on=es.filter(e=>data.edges.has(e)),hidden=n-on.length,totalValue=sum(es);
    const ratio=totalValue>0?sum(on)/totalValue:0;
    const field=i+'-'+k;
    const limit=state.track.limits[field]??cut(es,k==='output');
    const target=e=>src[e]===i?dst[e]:src[e];
    const incoming=k==='in'||k==='source'||k==='input';
    const heading=kind[es[0]]===0?'占'+(incoming?'进口量':'出口量'):k==='input'?'占工序投入':k==='use'?'占生产用途':k==='source'?'占国内产出':'';
    const rel=v=>v>.99995&&v<1?'&gt;99.99%':rate(v);
    const items=on.map(e=>{
      const j=target(e),caption=!kind[e]?an(j):name(j);
      return '<div class="s-branch-row">'+btn(caption,'expand:'+j,'s-rowname')+
        btn((k==='output'?qty(j,flow[e]):rate(flow[e]/totalValue))+' ›','edge:'+e,'link')+'</div>';
    }).join('');
    const unseen=es.filter(e=>!data.edges.has(e));
    // Count only new edges when a selected or pinned source is outside the top group.
    const first=cut(es),batch=on.length&&limit?8:Math.max(1,first);
    const next=hidden?es.indexOf(unseen[Math.min(batch,hidden)-1])+1:n;
    let extra='';
    if(hidden){
      const unit={in:' 个来源',out:' 个去向',input:' 种投入',use:' 种用途',source:' 个生产过程'}[k]||' 项';
      const title=(on.length?'再展开 ':'展开 ')+Math.min(batch,hidden)+' 项';
      extra='<p class="s-more">另有 '+hidden+unit+(heading?'，占 '+rel(1-ratio):'')+'</p><div class="s-buttons">'+
        btn(title,'more:'+i+':'+k+':'+next)+(next<n?btn('显示全部','more:'+i+':'+k+':'+n):'')+'</div>';
    }
    return '<div class="s-branch" data-branch="'+k+'"><div class="spread"><b>'+titles[k]+'</b><small>已显示 '+on.length+' / '+n+'</small></div>'+
      (heading?'<div class="spread s-coverage"><small>'+heading+'</small><b>'+rel(ratio)+'</b></div>'+bar(ratio):'')+items+extra+
      (field in state.track.limits&&k!=='output'?btn('恢复自动范围','more:'+i+':'+k+':-1','link'):'')+'</div>';
  }
  function nodeInfo(i){
    const product=i<N, parts=groupsAt(i);
    let h='<div class="kicker">'+an(i)+'　·　'+(product?'产品':'生产过程')+'　/　'+id(i)+'</div><h2>'+name(i)+'</h2><small>'+M.en[typ(i)]+'</small>';
    if(product){
      h+=grid([['初始可用量',qty(i,X[i])],['模型首轮进口',qty(i,imports[i])]]);
      const added=state.track.opened.includes(i)||state.track.e<0&&state.track.root===i;
      h+='<div class="s-buttons">'+(!added?btn('展开双向贸易','expand:'+i):'')+button('单品地图','tradeNode:'+i)+(produces[i]?button('模拟减产','shock:'+i):'')+'</div>';
    }else if(!ins[i].length)h+='<p>该过程没有模型内投入记录，产出取自外生数量。</p>';
    for(const [k,es] of Object.entries(parts))h+=branch(i,k,es);
    return h+'<p>点击名称继续展开，点击数字查看边的原始口径。已固定的路径会保留。</p>';
  }
  function linkInfo(e){
    const i=src[e],j=dst[e],k=kind[e];
    let h='<div class="kicker">'+edgeNames[k]+'　/　'+id(i)+' → '+id(j)+'</div>'+
      '<h2>'+(k?name(i)+' → '+name(j):an(i)+' → '+an(j))+'</h2><p>'+(k?an(i):name(i))+' · 首轮 '+qty(k===1?i:j,flow[e])+'</p>';
    if(k===0){
      h+=grid([['直接供应占比',rate(share(e))],['占目的地进口量',rate(flow[e]/imports[j])],['占来源地出口量',rate(params[e])],['目的地初始可用量',qty(j,X[j])]])+
        btn('展开这对地区的全部商品','pair:'+pairOf(e)+':'+e,'block primary');
    }else if(k===1){
      h+=grid([['占该产品生产用途',rate(params[e])],['占工序投入量',rate(flow[e]/food[j])]])+'<p>投入量占比不能衡量可替代性。</p>';
    }else if(k===2)h+='<p>单位投入产出系数 '+sig(params[e])+'。投入与产出使用各自的计量单位。</p>';
    else h+='<p>模型按初始外生数量计入此项产出。</p>';
    return h+'<h3>继续探索</h3>'+[i,j].map(z=>row(title(z),'s-expand:'+z,id(z),'展开')).join('')+
      '<p>数据来自 sparse_'+['trade','nu','alpha','beta'][k]+'.mtx</p>';
  }
  function chainPanel(){
    const t=state.track;
    let h='<div class="tabs s-tabs">'+(t.e>=0?btn('商品 '+byPair.get(pairOf(t.e)).length,'tab:goods',state.tab==='goods'?'sel':''):'')+
      btn('关系详情','tab:detail',state.tab==='detail'?'sel':'')+btn('固定 '+pins.size,'tab:pins',state.tab==='pins'?'sel':'')+'</div>';
    if(state.tab==='pins')return h+pinList();
    if(state.tab==='goods'&&t.e>=0)return h+commodityList();
    return h+(state.edge>=0?linkInfo(state.edge):nodeInfo(focus>=0?focus:t.root));
  }
  function csv(){
    const data=['出口地,进口地,代表商品,供应占比,首轮贸易量,单位,有贸易的商品种数,入选理由,吨数最大商品'];
    for(const r of viewRows)data.push([areaNames[r.u],areaNames[r.v],eName(r.e),share(r.e),flow[r.e],isAnimal(src[r.e])?'头或只':'吨',r.es.length,reason(r),r.big<0?'':eName(r.big)].join(','));
    download('FABIO-2013-overview.csv','\uFEFF'+data.join('\r\n'),'text/csv;charset=utf-8');
  }
  function act(action){
    const [key,v,k,n]=action.split(':'),i=Number(v);
    if(active()){
      if(key==='node'){selectNode(i);return true}
      if(key==='country'){mapArea(i);return true}
      if(key==='layer'&&i>=125){navigate({mode:'layer',k:i});return true}
    }
    if(!key.startsWith('s-'))return false;
    const t=state.track;
    switch(key){
      case 's-home':home();break;
      case 's-center':centerFocus();break;
      case 's-continue':if(previousTrack)open(previousTrack);break;
      case 's-area':mapArea(i);break;
      case 's-dir':mapArea(state.a,v);break;
      case 's-pair':route(i,k===undefined?-1:+k);break;
      case 's-good':route(pairOf(i),i);break;
      case 's-legacy':openTrade(typ(src[i]),area(dst[i]),'in',pairOf(i));break;
      case 's-tab':state.tab=v;inspect();break;
      case 's-pins':state.tab='pins';inspect();break;
      case 's-recall':if(pins.has(v))open(pins.get(v));break;
      case 's-pin':pin(v===undefined||t.e===i?t:newPath(i));break;
      case 's-remove':if(pins.has(v))pin(pins.get(v));break;
      case 's-expand':expand(i);break;
      case 's-detail':focus=i;state.edge=-1;state.tab='detail';paint();inspect();break;
      case 's-edge':details(i);break;
      case 's-more':setGroup(i,k,+n);break;
      case 's-page':state.page=Math.min(Math.max(0,Math.floor(i)),Math.ceil(viewRows.length/12)-1);clearHover();inspect();break;
      case 's-csv':csv();break;
      default:return false;
    }
    return true;
  }
  function shockTarget(){
    if(!isMap()&&state.track.e>=0&&produces[src[state.track.e]])return src[state.track.e];
    if(!isMap()&&focus>=0&&focus<N&&produces[focus])return focus;
    return undefined;
  }
  function exportSVG(svg,x,y,w){
    svg.insertAdjacentHTML('beforeend',text(x+w/2,y-10,$('counts').textContent+' · 直接供应占比以目的地同种商品初始可用量为分母',13));
  }
  return {initial,active,init,remember,home,render,ui,inspect,paint,rescale,act,pick,hover,clearHover,searchPairs,shockTarget,exportSVG};
})();

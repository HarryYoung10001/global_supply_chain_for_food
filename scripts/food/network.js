'use strict';

// All views use the same directed edge numbers and the same simulation kernel.
const Net=(()=>{
  const active=()=>state.mode==='network';
  const members=Array.from({length:192},()=>[]);
  const isLive=i=>ins[i].length+outs[i].length>0;
  const btn=(label,key,cl='')=>button(label,'net-'+key,cl);
  const aName=a=>areaNames[a]+' · '+M.codes[a];
  const byCode=code=>M.codes.indexOf(code);
  const at=(code,k)=>idx(byCode(code),k);
  const edge=(u,v)=>outs[u].find(e=>dst[e]===v);
  const product=i=>({i,e:-1});
  const route=e=>({i:src[e],e});
  const pctLoss=v=>v==null?'—':v===0?'0%':Math.abs(v)<.0001?(v>0?'&lt;0.01%':'增&lt;0.01%'):(100*v).toFixed(2)+'%';
  const isRoute=e=>e>=0&&kind[e]===0;
  const targetName=({i,e})=>isRoute(e)?an(i)+' → '+an(dst[e])+' · '+name(i):title(i);
  const role=({i,e})=>isRoute(e)?'交付':i<N?'本地产量':'工序产出';
  let areas,all,examples,round=9,A,B,watch=[],ratio=50,last;
  function scenarios(){
    const cn=k=>at('CHN',k),uk=k=>at('UKR',k),pt=k=>at('PRT',k);
    const soy=[cn(105),cn(104),cn(77),cn(76),at('JPN',104)];
    const maize=edge(uk(51),pt(51));
    const exportSoy=edge(at('BRA',106),cn(106));
    return [
      {i:cn(225),a:product(cn(225)),b:product(cn(105)),f:50,watch:soy},
      {i:uk(51),a:product(uk(51)),b:route(maize),f:100,watch:[pt(51),pt(82),pt(83),pt(76)]},
      {i:uk(233),a:product(uk(233)),b:product(uk(114)),f:100,
        watch:[uk(114),uk(113),at('GBR',114),at('GBR',113),at('IND',114)]},
      {i:src[exportSoy],e:exportSoy,a:route(exportSoy),
        b:{...route(exportSoy),supplier:at('USA',106),redirect:10},f:100,
        watch:[cn(106),cn(76),at('MEX',106),at('JPN',106),at('JPN',76)]}
    ];
  }
  function init(countries){
    all=nodes.filter(i=>isLive(i)||(i<N&&(X[i]>0||S[i]>0)));
    for(const i of all)members[area(i)].push(i);
    areas=countries.slice();
    if(areas.length!==186||all.length!==27618)throw Error('全网地区或初值索引不符');
    examples=scenarios();
    $('home').insertAdjacentHTML('beforebegin','<button id="netFlat" data-do="net-flat" hidden>平铺全网</button>');
    $('network').onclick=()=>{
      if(sim)stopLab();
      if(active()){fit();return}
      navigate(initial());
    };
    $('group').insertAdjacentHTML('afterend',
      '<select id="netArea" hidden aria-label="放大地区点阵">'+option(-1,'定位国家或地区')+
      areas.map(a=>option(a,aName(a))).join('')+'</select>'+
      '<select id="netEdges" hidden aria-label="背景连边">'+
      option('focus','主链与选中关系')+option('production','全部生产边 · 50,508')+
      option('trade','全部贸易边 · 650,545')+option('all','全部边 · 701,053')+'</select>');
    $('netArea').onchange=e=>+e.target.value<0?fit():showArea(+e.target.value);
    $('netEdges').onchange=()=>NetCanvas.draw();
    $('panel').addEventListener('input',e=>{
      if(e.target.id!=='netCut')return;
      ratio=+e.target.value;$('netRatio').textContent=ratio+'%';
    });
    $('panel').addEventListener('change',e=>{
      if(e.target.id==='netRound'){
        round=+e.target.value;refresh(false);
      }else if(e.target.id==='netNode'&&+e.target.value>=0)choose(+e.target.value);
    });
    NetCanvas.bind();
  }
  function solve(target,cut){
    const {i,e}=target,f=cut/100;
    if(!base)base=simulate();
    const series=isRoute(e)?simulate(-1,-1,f,-1,e,target.supplier,(target.redirect??0)/100):
      i<N?simulate(area(i),typ(i),f):simulate(-1,-1,f,i);
    return {...target,cut,series};
  }
  function loadCase(k){
    const c=examples[k];
    ratio=c.f;round=9;watch=c.watch.slice();
    A=solve(c.a,c.f);B=solve(c.b,c.g??c.f);
    return {mode:'network',layout:k===3?4:k,example:k,focus:c.i,edge:c.e??-1};
  }
  function initial(){
    return last?{...last}:loadCase(0);
  }
  function ui(){
    for(const s of ['netArea','netEdges','netQuick','netCanvas','netFlat'])$(s).hidden=!active();
    document.body.classList.toggle('network',active());
    $('network').classList.toggle('active',active());
    $('home').hidden=false;
    $('graph').hidden=active();
    $('save').textContent=active()?'导出当前图 PNG ↓':'导出当前图 SVG ↓';
    if(!active())return;
    $('explore').classList.remove('active');
    $('country').hidden=$('group').hidden=$('productionQuick').hidden=true;
    $('q').placeholder='查找地区、产品、工序或编号，例如 中国大豆压榨、P4467';
    $('home').textContent='放大主链';
    $('hint').textContent='点地区放大 · 点节点或贸易箭头设置干预 · 拖动平移，滚轮缩放';
  }
  function render(){
    if(state.experiment){
      const restore=r=>r?solve(r,r.cut):null;
      const exp=state.experiment;
      A=restore(exp.a);B=restore(exp.b);watch=exp.watch;round=exp.round;ratio=exp.ratio;
    }
    $('title').textContent='186 个地区';
    $('counts').textContent='27,609 个有边节点 + 9 个孤立产品 · 701,053 条边';
    $('legend').innerHTML='<span><i style="--c:#167a71"></i>产品</span><span><i style="--c:#b57521;border-radius:2px"></i>工序</span>'+
      '<span style="color:#2b689d">⟶ 贸易 · 蓝字为基准首轮量占目的地初值</span><span style="color:#99621c">⟶ 投入</span>'+
      '<span style="color:#16786c">⟶ 产出</span><span style="color:#a63624">红色深浅表示 A 的可用量损失</span>';
    $('tip').hidden=true;$('back').disabled=!historyStack.length;$('home').disabled=false;
    $('world').innerHTML='';$('netArea').value=-1;
    focus=state.focus;
    layout(!!state.flat);
    fit();inspect();
  }
  function layout(flat){
    state.flat=flat;
    $('netFlat').textContent=flat?'展示主链':'平铺全网';
    $('home').hidden=flat;
    NetCanvas.layout(flat?-1:state.layout);
  }
  function search(q,box){
    const hit=(keys,s)=>keys.some(w=>w.includes(s));
    const result=[];
    if(/^[ip]\d+$/.test(q)){
      const i=+q.slice(1)-1+(q[0]==='p'?N:0);
      if(all.includes(i)&&id(i).toLowerCase()===q)result.push(row(title(i),'net-node:'+i,id(i)));
    }else{
      const matches=[];
      for(const a of areas){
        if(hit(areaKeys[a],q))result.push(row(areaNames[a],'net-area:'+a,M.areas[a],'放大'));
        const rest=areaKeys[a].flatMap(w=>q.startsWith(w)?[q.slice(w.length)]:q.endsWith(w)?[q.slice(0,-w.length)]:[]).filter(Boolean);
        for(const i of members[a]){
          const keys=itemKeys[typ(i)];
          const score=rest.some(s=>keys.includes(s))?0:rest.some(s=>hit(keys,s))?1:
            keys.includes(q)?2:hit(keys,q)?3:4;
          if(score<4)matches.push({i,score});
        }
      }
      matches.sort((a,b)=>a.score-b.score||Number(focus>=0&&area(b.i)===area(focus))-Number(focus>=0&&area(a.i)===area(focus)));
      for(const {i} of matches.slice(0,30))result.push(row(title(i),'net-node:'+i,id(i),i<N?'产品':'工序'));
    }
    box.innerHTML=result.join('')||'<p>没有匹配的节点。可尝试「乌克兰玉米」或使用地区列表。</p>';box.hidden=false;
  }
  function showArea(a){
    state.area=a;state.edge=-1;state.focus=focus=-1;
    $('netArea').value=a;
    if(Net.members[a].some(i=>positions.get(i).big))layout(true);
    NetCanvas.zoomArea(a);inspect();
  }
  function choose(i,e=-1,center=true){
    delete state.area;state.focus=focus=i;state.edge=e;
    $('netArea').value=area(i);
    if(center)NetCanvas.locate(i,e);else NetCanvas.draw();
    inspect();
  }
  function selected(){
    const e=state.edge;
    if(isRoute(e))return route(e);
    if(e>=0)return product(kind[e]===1?dst[e]:src[e]);
    return focus>=0?product(focus):null;
  }
  function lossOf(run,i,t=round){
    if(!run||i>=N||!(base[t][i]>0))return null;
    return 1-run.series[t][i]/base[t][i];
  }
  function redirectBox(e){
    if(!isRoute(e))return '';
    const donors=ins[dst[e]].filter(j=>kind[j]===0&&j!==e&&outs[src[j]].some(o=>kind[o]===0&&dst[o]!==dst[e]));
    if(!donors.length)return '';
    const chosen=B?.e===e?B.supplier:null;
    const value=chosen!=null?B.redirect:10;
    return '<details class="netPolicy"><summary>用第三国调货补缺口</summary><label>从该产品的其他供应商中选择'+
      '<select id="netSupplier">'+donors.map(j=>'<option value="'+src[j]+'" '+(src[j]===chosen?'selected':'')+'>'+
        an(src[j])+' · '+id(src[j])+'</option>').join('')+'</select></label>'+
      '<label>把该供应商发往其他市场的出口转给'+an(dst[e])+
      '<select id="netShare">'+[0,5,10,20,25,50,75,100].map(n=>'<option value="'+n+'" '+(n===value?'selected':'')+'>'+n+'%</option>').join('')+
      '</select></label>'+btn('对比 A 受阻与 B 受阻后调货','redirect','primary block')+
      '<small>同时更新 A、B。每轮从其余目的地等比例调出，保持出口份额总和。负损失表示供应增加。</small></details>';
  }
  function shockBox(target){
    if(!target)return '';
    const {i,e}=target;
    if(i<N&&!produces[i]&&e<0)return '<p>该地没有记录这项产品的本地产出。可选择上游贸易交付。</p>';
    if(i>=N&&!outs[i].length)return '<p>该工序只有投入记录，无法削减其产出。</p>';
    const help=e>=0?'仅减少这条单向贸易边的交付，不改配出口。':i>=N?
      '同时削减该工序的 '+outs[i].length+' 项产出，投入不改配。':'削减本地生产端供给，首轮含库存，保留进口。';
    return '<div class="netEditor"><label for="netCut" class="spread"><b>'+role(target)+'持续削减</b><strong id="netRatio">'+ratio+'%</strong></label>'+
      '<input id="netCut" type="range" min="0" max="100" step="5" value="'+ratio+'">'+
      '<div class="tabs">'+btn('设为方案 A','run:A','primary')+btn('设为方案 B','run:B')+'</div><small>'+help+'</small>'+redirectBox(e)+'</div>';
  }
  function head(){
    if(focus<0){
      const ids=members[state.area];
      return '<div class="kicker">'+M.codes[state.area]+' ・ 地区点阵</div><h2>'+areaNames[state.area]+'</h2>'+
        '<p>左边是产品，右边是工序。点击点阵或从下方选择，共 '+ids.length+' 个节点。</p>'+
        '<select id="netNode" aria-label="选择地区内节点">'+option(-1,'定位产品或工序')+
        ids.map(i=>option(i,id(i)+' · '+name(i))).join('')+'</select>';
    }
    const e=state.edge,t=selected(),i=t.i;
    if(e>=0){
      const u=src[e],v=dst[e];
      return '<div class="kicker">'+edgeNames[kind[e]]+'　'+id(u)+' → '+id(v)+'</div><h2>'+
        (kind[e]===0?targetName(t):name(u)+' → '+name(v))+'</h2>'+
        '<p>首轮 '+qty(kind[e]===1?u:v,flow[e])+(isRoute(e)?' · 占目的地初值 '+pct(flow[e]/X[v]):' · 干预对象为'+title(i))+'</p>'+
        '<div class="netLinks">'+btn('起点 '+id(u),'node:'+u,'link')+btn('终点 '+id(v),'node:'+v,'link')+'</div>';
    }
    return '<div class="kicker">'+(i<N?'产品':'生产工序')+'　'+id(i)+'　·　'+ins[i].length+' 入 / '+outs[i].length+' 出</div>'+
      '<h2>'+title(i)+'</h2>'+(i<N?'<small>初始可用量 '+qty(i,X[i])+'　首轮库存 '+qty(i,S[i])+'</small>':'');
  }
  function lineInfo(run,letter){
    return '<div class="netPlan"><b>'+letter+'</b><span>'+(run?targetName(run)+' · '+role(run)+' −'+run.cut+'%':'无干预')+'</span>'+
      (run?btn('定位','find:'+letter,'link'):'')+'</div>'+
      (run?.supplier!=null?'<div class="netNote">另从'+an(run.supplier)+'调入其对其他市场出口的 '+run.redirect+'%</div>':'');
  }
  function results(){
    if(!A&&!B)return '<p>两组方案各自与同轮无冲击基准比较。点击上方对照实验可载入示例。</p>';
    const t=selected(),i=t?.e>=0?dst[t.e]:t?.i;
    const direct=i==null?[]:i<N?[i]:outs[i].map(e=>dst[e]);
    const targets=[...new Set([...direct,...watch])];
    const tab=targets.map(j=>'<button class="netItem" data-do="net-node:'+j+'"><span>'+title(j)+'</span><b>'+
        pctLoss(lossOf(A,j))+'</b><b>'+pctLoss(lossOf(B,j))+'</b></button>').join('');
    const values=i<N&&base[round][i]>0?'<div class="netValues">基准 '+qty(i,base[round][i])+
      (A?'　A '+qty(i,A.series[round][i]):'')+(B?'　B '+qty(i,B.series[round][i]):'')+'</div>':'';
    return lineInfo(A,'A')+lineInfo(B,'B')+
      '<div class="spread netRound"><b>可用量损失</b><select id="netRound" aria-label="全网干预轮次">'+
      base.map((_,t)=>'<option value="'+t+'" '+(round===t?'selected':'')+'>第 '+(t+1)+' 轮</option>').join('')+'</select></div>'+
      '<div class="netItem netHead"><span>与同轮基准相比</span><b>方案 A</b><b>方案 B</b></div>'+tab+values+
      '<div class="netLinks">'+btn('导出全网结果 CSV ↓','csv','link')+
      (A&&B?btn(state.showB?'着色 A':'着色 B','paint','link'):'')+
      (i<N?btn(watch.includes(i)?'取消关注':'持续关注','watch:'+i,'link'):'')+'</div>';
  }
  function neighbors(i,dir='out',page=0){
    const outgoing=dir==='out',ar=outgoing?outs[i]:ins[i];
    const list=ar.slice(page,page+8).map(e=>{
      const j=outgoing?dst[e]:src[e];
      return '<div class="netNeighbor">'+row(title(j),'net-node:'+j,edgeNames[kind[e]]+' · '+qty(kind[e]===1?src[e]:dst[e],flow[e]),'',strokes[kind[e]])+
        btn(kind[e]===0?'交付干预':'查看边','edge:'+e,'link')+'</div>';
    }).join('')||'<p>该方向没有关系。</p>';
    return '<h3>全部直接关系 · 按首轮量排列</h3><div class="tabs">'+
      btn('上游 '+ins[i].length,'list:in:0',outgoing?'':'sel')+
      btn('下游 '+outs[i].length,'list:out:0',outgoing?'sel':'')+'</div>'+list+
      '<div class="netLinks">'+(page?btn('上一页','list:'+dir+':'+(page-8),'link'):'')+
      (page+8<ar.length?btn('下一页','list:'+dir+':'+(page+8),'link'):'')+'</div>';
  }
  function inspect(reset=true){
    const config=r=>r?{i:r.i,e:r.e,cut:r.cut,supplier:r.supplier,redirect:r.redirect}:null;
    state.experiment={a:config(A),b:config(B),round,ratio,watch};
    last=state;
    $('legend').lastElementChild.textContent='红色为 '+(state.showB?'B':'A')+' 的可用量损失，紫色为增加';
    const panel=$('panel'),scroller=panel.parentNode,top=scroller.scrollTop;
    panel.innerHTML=head()+(focus>=0?btn('以此为中心展开主链 →','center','link netCenter'):'')+
      shockBox(selected())+results()+
      (focus>=0?'<section id="netNeighbors">'+neighbors(focus,outs[focus].length?'out':'in')+'</section>':'')+
      '<p>按 2013 年固定配比推演 10 轮。轮次表示模型迭代，基准为零时显示“—”。两方案独立运行。结果未计入价格和替代。</p>';
    scroller.scrollTop=reset?0:top;
    for(const b of $('netQuick').children)b.classList.toggle('sel',b.dataset.do==='net-case:'+state.example);
  }
  function refresh(reset=true){NetCanvas.draw();inspect(reset)}
  function exportResults(){
    const runName=r=>r?(r.e>=0?id(src[r.e])+'->'+id(dst[r.e]):id(r.i)):'';
    const rows=['轮次,产品ID,地区,产品,单位,同轮基准,A目标,A削减率,A可用量,A损失率,B目标,B削减率,B可用量,B损失率,B调货来源,B调货比例'];
    for(let i=0;i<N;i++){
      const values=r=>[runName(r),r?.cut/100,r?.series[round][i],lossOf(r,i)];
      rows.push([round+1,id(i),an(i),name(i),isAnimal(i)?'头或只':'吨',base[round][i],
        ...(A?values(A):Array(4)),...(B?values(B):Array(4)),
        B?.supplier==null?'':id(B.supplier),B?.redirect==null?'':B.redirect/100].join(','));
    }
    download('FABIO-interventions-'+(round+1)+'.csv','\ufeff'+rows.join('\r\n'),'text/csv;charset=utf-8');
  }
  function act(action){
    if(!action.startsWith('net-')||!active())return false;
    const [key,v,k]=action.slice(4).split(':'),i=+v;
    switch(key){
      case 'case':navigate(loadCase(i));break;
      case 'center':{
        const t=selected();
        navigate({...state,layout:3,flat:false,root:t.i,route:t.e,focus:t.i,edge:t.e});
        break;
      }
      case 'flat':layout(!state.flat);fit();inspect(false);break;
      case 'paint':state.showB=!state.showB;refresh(false);break;
      case 'clear':A=B=null;watch=[];state.example=-1;state.showB=false;refresh();break;
      case 'redirect':{
        const t=selected(),supplier=+$('netSupplier').value,redirect=+$('netShare').value;
        A=solve(t,ratio);B=solve({...t,supplier,redirect},ratio);
        const displaced=outs[supplier].filter(e=>kind[e]===0&&dst[e]!==dst[t.e]).slice(0,3).map(e=>dst[e]);
        watch=[...new Set([dst[t.e],...displaced,...watch])];
        state.example=-1;state.showB=true;refresh();break;
      }
      case 'run':{
        const t=selected();
        if(v==='A')A=solve(t,ratio);else B=solve(t,ratio);
        state.showB=v==='B';
        state.example=-1;refresh();break;
      }
      case 'find':{
        const run=v==='A'?A:B;ratio=run.cut;choose(run.i,run.e);break;
      }
      case 'list':$('netNeighbors').innerHTML=neighbors(focus,v,+k);break;
      case 'area':showArea(i);break;
      case 'node':choose(i);break;
      case 'edge':choose(src[i],i);break;
      case 'watch':watch=watch.includes(i)?watch.filter(j=>j!==i):[...watch,i];inspect(false);break;
      case 'csv':exportResults();break;
    }
    return true;
  }
  return {active,init,initial,ui,render,search,act,choose,showArea,members,edge,at,
    get areas(){return areas},get all(){return all},get primary(){return A},get round(){return round},
    get shown(){return state.showB?B:A},loss:i=>lossOf(state.showB?B:A,i)};
})();

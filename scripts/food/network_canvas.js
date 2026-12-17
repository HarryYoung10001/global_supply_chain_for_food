'use strict';

// One coordinate per ID. The labelled chain replaces those IDs in the country
// matrices. Display layers never change the adjacency lists or the model.
const NetCanvas=(()=>{
  const W=1200,H=686,band=261;
  const teal='#137969',amber='#af691c',ink='#153d36',blue='#266aa3';
  const routeColors=[blue,amber,teal,'#8056a3'];
  const hitEdges=[],regions=new Map(),big=new Set(),mainEdges=new Set(),cards=[];
  const readable=new Set();
  let canvas,ctx,overview=1,cache,scheduled=false,flat=false;
  // Promote the selected node, up to two domestic inputs and outputs, and the
  // largest incoming and outgoing route for the corresponding products.
  function neighborhood(card,connect){
    const root=state.root,home=area(root),prod=root<N;
    const domestic=ar=>ar.filter(e=>kind[e]>0);
    const incoming=domestic(ins[root]).slice(0,2).map(e=>src[e]);
    const outgoing=domestic(outs[root]).map(e=>dst[e]).filter(i=>!incoming.includes(i)).slice(0,2);
    const u=prod?root:incoming[0],v=prod?root:outgoing[0];
    const pin=state.route;
    const imports=u==null?[]:ins[u].filter(e=>kind[e]===0);
    const exports=v==null?[]:outs[v].filter(e=>kind[e]===0);
    const left=imports.find(e=>e===pin)??imports[0];
    const right=exports.find(e=>e===pin)??exports.find(e=>left==null||area(dst[e])!==area(src[left]));
    const avoid=right!=null&&left!=null&&area(src[left])===area(dst[right]);
    const from=avoid?imports.find(e=>area(src[e])!==area(dst[right])):left;
    const start=from!=null?281:8,end=right!=null?919:1192;
    const put=card(M.codes[home],start,end-start),mid=(start+end)/2;
    put(typ(root),mid,prod?110:158);
    for(const [j,i] of incoming.entries()){
      if(prod)put(typ(i),mid-240+130*j,207);
      else put(typ(i),start+97,incoming.length===1?158:112+j*98);
      connect(i,root);
    }
    for(const [j,i] of outgoing.entries()){
      if(prod)put(typ(i),mid+240-130*j,207);
      else put(typ(i),end-97,outgoing.length===1?158:112+j*98);
      connect(root,i);
    }
    if(from!=null){
      const i=src[from],put=card(M.codes[area(i)],8,261),y=positions.get(u).y;
      put(typ(i),202,y);connect(i,u);
      const e=ins[i].find(e=>kind[e]>=2);
      if(e!=null)connect(put(typ(src[e]),73,y),i);
    }
    if(right!=null){
      const i=dst[right],put=card(M.codes[area(i)],931,261),y=positions.get(v).y;
      put(typ(i),997,y);connect(v,i);
      const e=outs[i].find(e=>kind[e]===1);
      if(e!=null)connect(i,put(typ(dst[e]),1124,y));
    }
  }
  function layout(k){
    positions=new Map();lines=[];bounds=[0,0,W,H];
    big.clear();regions.clear();mainEdges.clear();cards.length=0;cache=null;
    const card=(code,x,w)=>{
      const a=M.codes.indexOf(code);
      cards.push({a,x,w});
      regions.set(a,{a,x:x+w-104,y:13,w:95,h:44,big:true});
      return (t,x,y)=>{
        const i=idx(a,t);
        if(!Net.members[a].includes(i)||big.has(i))throw Error('主链节点不符 '+id(i));
        big.add(i);positions.set(i,{x,y,big:true});return i;
      };
    };
    const connect=(...seq)=>seq.slice(1).forEach((v,j)=>{
      const e=Net.edge(seq[j],v);
      if(e==null)throw Error('主链缺少原始边 '+id(seq[j])+' → '+id(v));
      mainEdges.add(e);
    });
    flat=k===-1;
    if(k===0){
      const br=card('BRA',8,206),cn=card('CHN',224,644),jp=card('JPN',878,314);
      const meal=cn(104,516,114),mill=cn(225,396,114);
      const hog=jp(77,1142,114);
      connect(br(226,58,114),br(106,160,114),cn(106,279,114),mill,meal,
        jp(104,933,114),jp(196,1044,114),hog);
      connect(mill,cn(105,396,211));
      connect(meal,cn(196,516,211),cn(77,619,211),cn(197,719,211),cn(76,816,211));
      connect(hog,jp(197,1142,211),jp(76,1006,211));
    }else if(k===1){
      const uk=card('UKR',8,465),pt=card('PRT',483,709);
      const maize=uk(51,324,114),imported=pt(51,556,114);
      connect(uk(179,116,114),maize,imported,pt(202,718,114),pt(82,850,114),pt(203,985,114),pt(83,1126,114));
      connect(maize,uk(202,324,211),uk(82,119,211));
      connect(imported,pt(196,718,211),pt(77,850,211),pt(197,985,211),pt(76,1126,211));
    }else if(k===2){
      const uk=card('UKR',8,567),gb=card('GBR',585,372),ind=card('IND',967,225);
      const mill=uk(233,337,114),oil=uk(114,494,114),meal=uk(113,494,211);
      connect(uk(232,85,114),uk(112,211,114),mill,oil,gb(114,664,114));
      connect(mill,meal,gb(113,664,211));
      connect(oil,ind(114,1081,211));
    }else if(k===3)neighborhood(card,connect);
    else if(k===4){
      const br=card('BRA',8,232),cn=card('CHN',250,350),us=card('USA',610,310),mx=card('MEX',930,262);
      const soy=cn(106,412,112),supplier=us(106,768,112),mexico=mx(106,1061,112);
      connect(br(226,66,112),br(106,177,112),soy,cn(225,412,211),cn(104,533,211));
      connect(us(226,768,211),supplier,soy);
      connect(supplier,mexico);
    }
    const others=Net.areas.filter(a=>!regions.has(a)).sort((a,b)=>
      region(Net.members[a][0])-region(Net.members[b][0])||M.codes[a].localeCompare(M.codes[b]));
    for(const [j,a] of others.entries()){
      regions.set(a,flat?
        {a,x:8+(j%17)*69.8,y:32+Math.floor(j/17)*59.3,w:66.5,h:55.9,big:false}:
        {a,x:8+(j%21)*56.5,y:291+Math.floor(j/21)*43.4,w:53.5,h:40.7,big:false});
    }
    // Products occupy a fixed 13 x 10 array; processes occupy the next one.
    // Leaving gaps for absent activities makes the same product comparable across countries.
    for(const [a,r] of regions){
      r.dx=r.w/28;r.dy=(r.h-(r.big?0:14))/10.8;
      r.y0=r.y+(r.big?0:14);
      for(const i of Net.members[a]){
        if(big.has(i))continue;
        const t=typ(i)-(i<N?0:125);
        positions.set(i,{x:r.x+(1+t%13+(i<N?0:14))*r.dx,
          y:r.y0+(.9+Math.floor(t/13))*r.dy,r});
      }
    }
    if(positions.size!==Net.all.length||regions.size!==186)throw Error('全图节点未完全定位');
    for(const e of mainEdges)line(e);
    $('netEdges').options[0].textContent=flat?'选中节点的关系':'主链与选中关系';
  }
  function frame(x,y,w,h,pad=8,limit=65){
    const vw=canvas.clientWidth,vh=canvas.clientHeight;
    zoom=Math.min(limit,(vw-pad*2)/w,(vh-pad*2)/h);
    tx=(vw-zoom*w)/2-x*zoom;ty=(vh-zoom*h)/2-y*zoom;
    draw();
  }
  function fit(){
    overview=Math.min((canvas.clientWidth-8)/W,(canvas.clientHeight-8)/H);
    frame(0,0,W,H,4);$('netArea').value=-1;
  }
  function top(){
    const vw=canvas.clientWidth,vh=canvas.clientHeight;
    const w=Math.min(W,Math.max(435,vw/(vh-30)*band));
    const cx=focus>=0&&big.has(focus)?positions.get(focus).x:W/2;
    frame(Math.min(W-w,Math.max(0,cx-w/2)),0,w,band,6);
  }
  function zoomArea(a){
    const r=regions.get(a);
    frame(r.x,r.y,r.w,r.h,20);
  }
  function locate(i,e){
    if(e>=0&&!mainEdges.has(e)){
      const p=positions.get(src[e]),q=positions.get(dst[e]);
      const margin=p.big||q.big?50:5;
      frame(Math.min(p.x,q.x)-margin,Math.min(p.y,q.y)-margin,
        Math.abs(p.x-q.x)+2*margin,Math.abs(p.y-q.y)+2*margin,14);
    }else if(big.has(i)){
      if(zoom>2*overview||tx>25||ty>25||ty+band*zoom>canvas.clientHeight+30||
         tx+zoom*positions.get(i).x<20||tx+zoom*positions.get(i).x>canvas.clientWidth-20)top();
      else draw();
    }else zoomArea(area(i));
  }
  function label(value,x,y,sz,color=ink,weight=500,align='center',max=Infinity){
    ctx.fillStyle=color;ctx.textAlign=align;ctx.textBaseline='middle';
    ctx.font=weight+' '+sz+'px "Segoe UI","Microsoft YaHei",sans-serif';
    if(Number.isFinite(max))ctx.fillText(value,x,y,max);else ctx.fillText(value,x,y);
  }
  function box(x,y,w,h,r,fill,border,width=1){
    ctx.beginPath();ctx.roundRect(x,y,w,h,r);
    if(fill){ctx.fillStyle=fill;ctx.fill()}
    if(border){ctx.lineWidth=width;ctx.strokeStyle=border;ctx.stroke()}
  }
  function dot(x,y,r,fill,border,width=1){
    ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();
    if(border){ctx.lineWidth=width;ctx.strokeStyle=border;ctx.stroke()}
  }
  function segment(x,y,u,v,c,width=1){
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.strokeStyle=c;ctx.lineWidth=width;ctx.stroke();
  }
  function visible(r){
    return tx+(r.x+r.w)*zoom>=0&&ty+(r.y+r.h)*zoom>=0&&tx+r.x*zoom<canvas.clientWidth&&ty+r.y*zoom<canvas.clientHeight;
  }
  function colorAt(i){
    const loss=Net.loss(i);
    if(loss<-.0001)return '#764499';
    if(loss>=.25)return '#a93220';
    if(loss>=.05)return '#da5529';
    if(loss>=.0001)return '#ed9054';
    if(!ins[i].length&&!outs[i].length)return '#8b94a2';
    return i<N?teal:amber;
  }
  function ground(){
    readable.clear();
    for(const {a,x,w} of cards){
      if(!visible({x,y:5,w,h:band}))continue;
      box(x,7,w,band-7,10,'#fffefa',area(focus)===a?'#74a89c':'#c8d8d0',1.5);
      box(x+1,8,w-2,54,9,'#eff5ee');
      segment(x+1,62,x+w-1,62,'#d7e5db');
      label(areaNames[a],x+15,26,19,ink,700,'left',w-125);
      label(M.codes[a]+'   '+Net.members[a].length+' 个节点',x+15,47,13,'#526f66',500,'left',w-121);
    }
    const y=flat?16:277;
    label((flat?'全部 ':'其余 ')+(regions.size-cards.length)+' 个地区',10,y,15,ink,700,'left');
    label('每个点对应一个节点，左侧为产品，右侧为工序。点击地区放大。',148,y,14,'#49695f',500,'left');
    label(Net.shown?'方案 '+(state.showB?'B':'A')+'  ·  第 '+(Net.round+1)+' 轮':'未施加干预',1190,y,14,Net.shown?'#a53824':ink,650,'right');
    for(const [a,r] of regions){
      if(!visible(r))continue;
      readable.add(a);
      if(r.big)continue;
      const chosen=state.area===a||(focus>=0&&area(focus)===a);
      const s=palette[region(Net.members[a][0])];
      box(r.x,r.y,r.w,r.h,2.4,'#fffffc',chosen?blue:'#d5dfd9',Math.min(chosen?1.5:.65,3/zoom));
      box(r.x+.4,r.y+.4,r.w-.8,13.2,2,s+'19');
      const detail=zoom>2.3;
      const n=areaNames[a];
      label(detail?n+'  '+M.codes[a]:n.length>4?M.codes[a]:n,r.x+r.w/2,r.y+(detail?4.6:7.5),
        detail?Math.min(3.7,30/zoom):flat?13.5:11.5,'#294d43',630,'center',r.w-4);
      if(detail){
        const products=Net.members[a].filter(i=>i<N).length;
        label('产品 '+products,r.x+r.w*.25,r.y+10.6,Math.min(2.4,17/zoom),teal,600);
        label('工序 '+(Net.members[a].length-products),r.x+r.w*.75,r.y+10.6,Math.min(2.4,17/zoom),amber,600);
      }
    }
  }
  // Accumulate line density instead of stroking hundreds of thousands of
  // overlapping paths on each zoom. Use the actual node coordinates, including
  // self-use loops and very small flows. Each record contributes one line.
  function density(start,end){
    const bins=new Uint32Array(W*H),xx=new Int32Array(size),yy=new Int32Array(size);
    for(const [i,p] of positions){xx[i]=Math.round(p.x);yy[i]=Math.round(p.y)}
    for(let e=start;e<end;e++){
      const u=src[e],v=dst[e],dx=xx[v]-xx[u],dy=yy[v]-yy[u];
      const steps=Math.max(Math.abs(dx),Math.abs(dy),1);
      let x=(xx[u]<<16)+32768,y=(yy[u]<<16)+32768;
      const sx=Math.round((dx<<16)/steps),sy=Math.round((dy<<16)/steps);
      for(let j=0;j<=steps;j++,x+=sx,y+=sy)bins[(y>>16)*W+(x>>16)]++;
    }
    return bins;
  }
  function background(){
    const mode=$('netEdges').value;
    if(mode==='focus')return;
    if(!cache)cache={};
    const split=M.counts[0];
    for(const trade of [true,false]){
      if(mode!=='all'&&(mode==='trade')!==trade)continue;
      const start=trade?0:split,end=trade?split:total;
      if(!cache[start]){
        const raster=document.createElement('canvas');
        raster.width=W;raster.height=H;
        const c=raster.getContext('2d'),img=c.createImageData(W,H),v=img.data;
        const bins=density(start,end);
        for(let j=0;j<bins.length;j++){
          if(!bins[j])continue;
          v[4*j]=trade?34:134;v[4*j+1]=trade?97:85;v[4*j+2]=trade?164:18;
          v[4*j+3]=trade?Math.min(83,Math.log1p(bins[j])*10):Math.min(95,Math.log1p(bins[j])*24);
        }
        c.putImageData(img,0,0);cache[start]=raster;
      }
      ctx.save();ctx.globalAlpha=zoom>2?.4:1;ctx.drawImage(cache[start],0,0);ctx.restore();
      canvas.dataset.edgeCount=Number(canvas.dataset.edgeCount)+end-start;
    }
  }
  function related(){
    const chosen=state.edge,incident=chosen>=0?[chosen]:focus<0?[]:[...ins[focus],...outs[focus]];
    const neighbors=new Set();
    for(const e of incident){
      const p=positions.get(src[e]),q=positions.get(dst[e]);
      neighbors.add(src[e]);neighbors.add(dst[e]);
      if(mainEdges.has(e))continue;
      const strong=chosen>=0||incident.length<=10,c=routeColors[kind[e]];
      ctx.save();ctx.globalAlpha=strong?.9:Math.max(.07,Math.min(.7,1.9/Math.sqrt(incident.length)));
      segment(p.x,p.y,q.x,q.y,c,(strong?2.2:1.05)/zoom);
      const d=Math.hypot(q.x-p.x,q.y-p.y);
      if(d*zoom>13){
        const angle=Math.atan2(q.y-p.y,q.x-p.x),l=(strong?7:4)/zoom;
        arrow(p.x+(q.x-p.x)*.64,p.y+(q.y-p.y)*.64,angle,l,c);
      }
      ctx.restore();
    }
    return neighbors;
  }
  function smallNodes(neighbors){
    for(const a of readable){
      const r=regions.get(a);
      const d=r.dx*zoom,mini=d<5;
      if(d>11)segment(r.x+r.w/2,r.y0,r.x+r.w/2,r.y+r.h,'#d9e3da',1/zoom);
      for(const i of Net.members[a]){
        if(big.has(i))continue;
        const p=positions.get(i),chosen=i===focus||state.edge>=0&&dst[state.edge]===i;
        const hot=neighbors.has(i);
        const c=colorAt(i),rad=r.dx*(mini?.38:d<25?.27:.18);
        if(i<N)dot(p.x,p.y,rad,c);
        else{ctx.fillStyle=c;ctx.fillRect(p.x-rad,p.y-rad,2*rad,2*rad)}
        if(chosen||hot&&d>6){
          const radius=Math.max(rad*1.35,(chosen?5:3)/zoom);
          dot(p.x,p.y,radius,'transparent',chosen?'#123eae':blue,(chosen?2:1.1)/zoom);
        }
        if(d>18){
          const short=d>55?name(i):d>29?name(i).slice(0,3):name(i).slice(0,2);
          label(short,p.x,p.y+.56*r.dx,Math.min(.42*r.dx,13/zoom),ink,550,'center',.9*r.dx);
        }
      }
    }
  }
  function arrow(x,y,angle,l,c){
    ctx.save();ctx.translate(x,y);ctx.rotate(angle);
    ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(-l,-l*.5);ctx.lineTo(-l,l*.5);ctx.closePath();
    ctx.fillStyle=c;ctx.fill();ctx.restore();
  }
  function chain(){
    hitEdges.length=0;
    for(const e of mainEdges){
      const u=src[e],v=dst[e],p=positions.get(u),q=positions.get(v);
      const dx=q.x-p.x,dy=q.y-p.y,d=Math.hypot(dx,dy),ux=dx/d,uy=dy/d;
      const start=u<N?13:Math.min(39/Math.abs(ux),18/Math.abs(uy));
      const end=v<N?15:Math.min(41/Math.abs(ux),20/Math.abs(uy));
      const x=p.x+ux*start,y=p.y+uy*start,a=q.x-ux*end,b=q.y-uy*end;
      const selected=state.edge===e,trade=kind[e]===0;
      const c=selected?'#b53622':routeColors[kind[e]];
      segment(x,y,a,b,c,selected?4:trade?2.8:2.2);arrow(a,b,Math.atan2(dy,dx),9,c);
      hitEdges.push({x,y,a,b,e});
      if(trade){
        const tx=(x+a)/2,ty=(y+b)/2-15;
        box(tx-32,ty-10,64,20,5,'#ecf4fb');
        label(pct(flow[e]/X[v]),tx,ty,14,blue,650);
        hitEdges.push({x:tx-30,y:ty,a:tx+30,b:ty,e});
      }
    }
    for(const i of big){
      const {x,y}=positions.get(i),prod=i<N;
      const selected=i===focus&&state.edge<0,c=colorAt(i),l=Net.loss(i);
      if(prod){
        if(selected)dot(x,y,18,'#edf4ff',blue,2.4);
        dot(x,y,11,c,'#ffffff',1.4);
        const vertical=[...mainEdges].some(e=>[src[e],dst[e]].includes(i)&&
          positions.get(src[e]===i?dst[e]:src[e]).x===x&&positions.get(src[e]===i?dst[e]:src[e]).y>y);
        const below=[...mainEdges].some(e=>dst[e]===i&&positions.get(src[e]).y<y);
        const nameX=vertical?x-39:x,nameY=y+26;
        const lossX=below?x-40:x;
        // Keep short labels legible over the fine lines of the other layers.
        box(nameX-Math.min(46,name(i).length*8.5+2),nameY-9,Math.min(92,name(i).length*17+4),18,2,'#fffefaed');
        label(name(i),nameX,nameY,16,ink,650,'center',91);
        if(Math.abs(l)>=.0001){
          box(lossX-30,y-34,60,18,3,'#fffefaef');
          label((l>0?'−':'+')+(Math.abs(l)*100).toFixed(2)+'%',lossX,y-25,14.4,l>0?'#aa351d':'#764499',700);
        }
      }else{
        if(selected)box(x-42,y-22,84,44,9,'#e6f4f9',blue,2.5);
        box(x-38,y-17,76,34,6,'#fff4d8',amber,1.5);
        label(name(i),x,y,15,'#744611',650,'center',69);
      }
    }
  }
  function draw(){
    if(!Net.active()||!canvas)return;
    const scale=Math.min(2,window.devicePixelRatio||1);
    const w=Math.round(canvas.clientWidth*scale),h=Math.round(canvas.clientHeight*scale);
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    ctx.setTransform(1,0,0,1,0,0);
    ctx.fillStyle='#f4f8f4';ctx.fillRect(0,0,w,h);
    ctx.setTransform(zoom*scale,0,0,zoom*scale,tx*scale,ty*scale);
    canvas.dataset.edgeCount=0;
    ground();background();smallNodes(related());chain();
    canvas.dataset.nodeCount=positions.size;canvas.dataset.countries=regions.size;
    $('scale').textContent=Math.round(zoom/overview*100)+'%';
  }
  function request(){
    if(!scheduled)requestAnimationFrame(()=>{scheduled=false;draw()});
    scheduled=true;
  }
  function hit(x,y){
    x=(x-tx)/zoom;y=(y-ty)/zoom;
    for(const i of big){
      const p=positions.get(i);
      if(Math.abs(x-p.x)<(i<N?28:40)&&Math.abs(y-p.y-(i<N?6:0))<(i<N?30:20))return {i};
    }
    for(const r of regions.values()){
      if(x<r.x||y<r.y||x>r.x+r.w||y>r.y+r.h)continue;
      if(r.dx*zoom>=5){
        for(const i of Net.members[r.a]){
          const p=positions.get(i);
          if(!p.big&&Math.abs(x-p.x)<r.dx*.5&&Math.abs(y-p.y)<r.dy*.5)return {i};
        }
      }
      return {a:r.a};
    }
    for(const l of hitEdges){
      const dx=l.a-l.x,dy=l.b-l.y;
      const t=Math.max(0,Math.min(1,((x-l.x)*dx+(y-l.y)*dy)/(dx*dx+dy*dy)));
      if(Math.hypot(x-l.x-dx*t,y-l.y-dy*t)<10)return {e:l.e};
    }
    for(const r of cards)if(x>=r.x&&x<=r.x+r.w&&y>=7&&y<62)return {a:r.a};
    return {};
  }
  function hint(h){
    if(h.i!=null){
      const i=h.i,l=Net.loss(i);
      return title(i)+' · '+id(i)+(l!=null?' · '+(state.showB?'B':'A')+' 损失 '+pct(l):'')+' · '+ins[i].length+' 入 / '+outs[i].length+' 出';
    }
    if(h.e!=null){
      const e=h.e,u=src[e],v=dst[e];
      return title(u)+' → '+title(v)+' · 首轮 '+qty(kind[e]===1?u:v,flow[e])+
        (kind[e]===0?' · 占目的地初值 '+pct(flow[e]/X[v])+' · 点击干预交付':'');
    }
    if(h.a!=null)return areaNames[h.a]+' · '+Net.members[h.a].length+' 个节点 · 点击放大';
    return '';
  }
  function bind(){
    canvas=$('netCanvas');ctx=canvas.getContext('2d');
    const points=new Map();
    const local=e=>{const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]};
    const dist=()=>{const [a,b]=points.values();return Math.hypot(a[0]-b[0],a[1]-b[1])};
    let drag,pinch;
    canvas.addEventListener('wheel',e=>{
      e.preventDefault();$('tip').hidden=true;
      magnify(Math.exp(-Math.max(-180,Math.min(180,e.deltaY))*.003),...local(e));
    },{passive:false});
    canvas.onpointerdown=e=>{
      canvas.setPointerCapture(e.pointerId);$('tip').hidden=true;
      const [x,y]=local(e);points.set(e.pointerId,[x,y]);
      if(points.size>1){drag=null;pinch=dist();return}
      drag={x,y,tx,ty};
    };
    canvas.onpointermove=e=>{
      const [x,y]=local(e);
      if(points.has(e.pointerId))points.set(e.pointerId,[x,y]);
      if(points.size>1){
        const d=dist();if(pinch>0)magnify(d/pinch,x,y);pinch=d;return;
      }
      if(drag){
        if(!drag.moved&&Math.hypot(x-drag.x,y-drag.y)<4)return;
        drag.moved=true;tx=drag.tx+x-drag.x;ty=drag.ty+y-drag.y;request();return;
      }
      const text=hint(hit(x,y));
      canvas.style.cursor=text?'pointer':'grab';
      if(text)tip(e,text);else $('tip').hidden=true;
    };
    canvas.onpointerup=e=>{
      points.delete(e.pointerId);const d=drag;drag=null;$('tip').hidden=true;
      if(!d||d.moved)return;
      const h=hit(...local(e));
      if(h.i!=null)Net.choose(h.i,-1,false);
      else if(h.e!=null)Net.choose(src[h.e],h.e,false);
      else if(h.a!=null)Net.showArea(h.a);
      if(innerWidth<=820&&(h.i!=null||h.e!=null)&&!document.body.classList.contains('wide'))
        $('panel').scrollIntoView({block:'start'});
    };
    canvas.onpointercancel=e=>{points.delete(e.pointerId);drag=null};
    canvas.onpointerleave=()=>{$('tip').hidden=true};
  }
  function save(){
    const a=document.createElement('a');
    a.href=canvas.toDataURL();a.download='FABIO-2013-network.png';a.click();
  }
  return {layout,bind,draw,fit,top,locate,zoomArea,save};
})();

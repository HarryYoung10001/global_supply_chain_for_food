'use strict';

// Run after build.py. The page is loaded from disk, with the browser offline.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const home = require('node:os').homedir();
const bundled = path.join(home,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const {chromium} = require(process.env.PLAYWRIGHT_PATH || (fs.existsSync(bundled) ? bundled : 'playwright'));
const output = path.resolve(__dirname,'../../outputs');
const url = pathToFileURL(path.join(output,'food_network.html')).href;
const shell = path.join(home,'AppData/Local/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-win64/chrome-headless-shell.exe');
const executablePath = process.env.CHROMIUM_PATH || (fs.existsSync(shell) ? shell : undefined);

async function verify() {
  const browser = await chromium.launch({executablePath});
  const errors = [];
  try {
    const p = await browser.newPage({viewport:{width:1440,height:920},acceptDownloads:true});
    p.setDefaultTimeout(8000);
    p.on('pageerror',e=>errors.push(e.stack));
    p.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
    p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
    await p.context().setOffline(true);
    const ready = async()=>{
      await p.goto(url);
      await p.waitForSelector('body[data-ready=yes]');
    };
    const click = s=>p.locator(s).first().click();
    const action = s=>click('[data-do="'+s+'"]');
    const product = k=>click('[data-commodity="'+k+'"] .s-rowname');
    const node = i=>click('.s-vertex[data-i="'+i+'"]');
    const count = async(s,n)=>assert.equal(await p.locator(s).count(),n,s);
    const txt = async(s,word)=>{
      const text=await p.locator(s).textContent();
      assert.ok(text.includes(word),s+' missing '+word+' in '+text.slice(0,540));
    };
    const search = async q=>{await p.fill('#q',q);await p.press('#q','Enter')};
    const view = ()=>p.evaluate(()=>[zoom,tx,ty]);
    const noOverflow = async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const shot = async name=>{
      await p.mouse.move(2,2);
      await p.waitForTimeout(230);
      await p.screenshot({path:path.join(output,'food_supply_'+name+'.png')});
    };
    const download = async selector=>{
      const [d] = await Promise.all([p.waitForEvent('download'),click(selector)]);
      return fs.readFileSync(await d.path(),'utf8');
    };
    const svg = async()=>{
      const doc=await download('#save');
      assert.ok(await p.evaluate(s=>!new DOMParser().parseFromString(s,'image/svg+xml').querySelector('parsererror'),doc));
      assert.ok(!doc.includes('NaN'));
      return doc;
    };

    await ready();
    await txt('#counts','185 个地区 · 336 条连线');
    await count('.s-country',185);
    await count('.s-arc',336);
    await count('[data-pair="4261"]',1);
    await count('[data-pair="25573"]',1);
    await txt('#s-labels','41.17%');
    await shot('world');
    assert.ok((await svg()).includes('41.17%'));
    const overview=(await download('[data-do="s-csv"]')).trim().split(/\r?\n/);
    assert.equal(overview.length,337);
    assert.equal(overview.filter(l=>l.includes('两项入选')).length,34);
    assert.ok(overview.find(l=>l.startsWith('菲律宾,中国大陆,椰粕,0.85919')));
    await p.selectOption('#mapPick','dep');await count('.s-arc',185);
    await p.selectOption('#mapPick','mass');await count('.s-arc',185);
    await p.selectOption('#mapPick','all');
    await action('s-page:1');assert.equal(await p.inputValue('#s-page'),'2');
    await action('s-page:0');
    await click('.s-country[data-i="37"]');
    await action('s-dir:in');
    await count('#partnerPick option',184);
    await txt('#panel','85.92%');
    await click('#home');
    await click('#plus');await click('#plus');
    await count('[data-pair-label="4261"] [data-good]',3);
    await click('[data-pair-label="4261"] [data-good]:nth-of-type(3)');
    await txt('#title','豆油');
    await click('#home');await click('#fit');
    const rect=await p.locator('#graph').boundingBox();
    await p.mouse.move(rect.x+33,rect.y+30);
    await p.mouse.down();await p.mouse.move(rect.x+79,rect.y+51,{steps:4});await p.mouse.up();
    await click('#plus');
    const before=await view();
    await click('[data-pair-label="4261"] [data-good]');
    await txt('#title','巴西 → 中国大陆 · 大豆');
    await count('[data-commodity]',72);
    for(const text of ['41.17%','48.95%','94.29%','79.29%','3,092.25 万吨','反向 67 种'])await txt('#panel',text);
    await shot('chain');
    assert.ok((await svg()).includes('大豆压榨'));
    await p.fill('#sFilter','豆油');
    await count('[data-commodity]:visible',1);
    await p.fill('#sFilter','');
    await click('.s-current .link');
    await txt('[data-branch="in"]','已显示 3 / 73');
    await txt('[data-branch="in"]','94.29%');
    await txt('[data-branch="use"]','85.24%');
    await txt('[data-branch="use"]','7.93%');
    await click('[data-branch="in"] .link');
    for(const text of ['41.17%','48.95%','75.24%'])await txt('#panel',text);
    await action('s-tab:goods');
    await action('s-pin');
    await product(105);
    await txt('#panel','3.82%');
    await txt('#panel','不能相加');
    await count('.s-vertex[data-i="4730"]',1);
    assert.ok(await p.evaluate(()=>[idx(37,225),idx(22,105)].every(i=>lines.some(l=>l.u===i&&l.v===4730))));
    await shot('compare');
    await action('s-pin');await product(104);await txt('#supplyQuick','已固定 2');
    await action('s-tab:pins');await click('.s-pinrow .link');
    await count('.s-pinrow',1);
    await click('.s-pinrow .link');
    await count('.s-pinrow',0);
    await txt('#title','豆粕');
    await action('s-tab:goods');await product(106);
    await node(28466);
    await txt('[data-branch="output"]','豆油');
    await txt('[data-branch="output"]','豆粕');
    await node(28437);
    await txt('[data-branch="input"]','已显示 8 / 39');
    await txt('[data-branch="input"]','82.72%');
    await txt('[data-branch="input"]','另有 31 种投入，占 17.28%');
    await count('[data-branch="input"] .s-branch-row',8);
    await action('s-more:28437:input:16');
    await count('[data-branch="input"] .s-branch-row',16);
    await action('s-more:28437:input:39');
    await count('[data-branch="input"] .s-branch-row',39);
    await action('s-more:28437:input:-1');
    await count('[data-branch="input"] .s-branch-row',8);
    await click('#home');await p.waitForTimeout(125);assert.deepEqual(await view(),before);
    await action('s-continue');
    await count('.s-vertex[data-i="28437"]',1);
    await action('s-tab:goods');await action('s-pair:7126');
    await count('[data-commodity]',67);
    await search('巴西→中国');await count('[data-commodity]',72);
    await node(28467);
    assert.ok(await p.evaluate(()=>lines.filter(l=>[l.u,l.v].includes(28467)).length===2));
    await count('.s-vertex[data-i="4731"]',1);
    await search('意大利小麦');
    await txt('[data-branch="in"]','82.12%');
    await txt('[data-branch="in"]','另有 107 个来源');
    await search('I4732');
    await txt('[data-branch="in"]','94.29%');
    await count('[data-branch="out"] .s-branch-row',8);
    await action('s-more:4731:in:73');
    await txt('[data-branch="in"]','73 / 73');
    await click('#fit');await click('#sCenter');
    await search('P4438');
    await txt('#panel','82.72%');
    await click('#home');
    await click('#home');
    console.log('Overview, drill-down, shares, dual selection, loops, expansion and navigation passed.');

    // All overview arrows must open valid directed graphs, including the small islands.
    const geography = await p.evaluate(()=>{
        const arrows=[...document.querySelectorAll('.s-arc')].map(g=>Number(g.dataset.pair));
        const codes=[];
        let max=0,min=1,edges=0;
        const verify=(test,msg)=>{if(!test)throw Error(state.mode+' '+$('title').innerText+' '+msg)};
        verify(new Set(arrows).size===336,'routes');
        for(const key of arrows){
          Supply.act('s-pair:'+key);
          const {e,root}=state.track;
          codes.push(key*125+typ(root));
          const route=byPair.get(key),actual=flow[e]/X[root];
          verify(route.includes(e)&&route.every(j=>flow[j]/X[dst[j]]<=actual+1e-12),'representative item');
          verify($('panel').querySelectorAll('[data-commodity]').length===route.length,'complete product list');
          verify(positions.size===$('world').querySelectorAll('.s-vertex').length,'rendered nodes');
          verify(lines.length===$('world').querySelectorAll('[data-edge]').length,'rendered edges');
          const shown=new Set(lines.map(l=>l.e));
          verify(shown.size===lines.length&&shown.has(e),'unique edges');
          const grouped=boxes.flatMap(z=>z.ids);
          verify(grouped.length===positions.size&&new Set(grouped).size===positions.size,'unique grouping');
          for(const [i,p] of positions){
            verify(Number.isFinite(p.x+p.y),'coordinates');
            if(i>=N)verify(outs[i].every(j=>shown.has(j)),'all outputs');
          }
          for(const {u,v,k} of lines){
            verify(positions.has(u)&&positions.has(v),'endpoints');
            verify(!k?area(u)!==area(v)&&typ(u)===typ(v)&&u<N&&v<N:
              area(u)===area(v)&&(k===1?u<N&&v>=N:u>=N&&v<N),'edge types');
          }
          const incoming=ins[root].filter(j=>kind[j]===0);
          const expected=new Set([e]);
          let vol=0;
          for(const j of incoming.slice(0,8)){
            if(vol>=imports[root]*.9)break;
            vol+=flow[j];expected.add(j);
          }
          verify(incoming.every(j=>shown.has(j)===expected.has(j)),'import coverage');
          max=Math.max(max,positions.size);min=Math.min(min,zoom);edges+=shown.size;
        }
        return {arrows:arrows.length,max,edges,min,codes:codes.sort((a,b)=>a-b).join(',')};
      });
    const digest=require('node:crypto').createHash('sha256').update(geography.codes).digest('hex');
    assert.equal(digest,'4d3d00fda2f263905fb05e64365516a7ed4a518624c266117a3303a3f88e5bf5');
    console.log('All overview routes verified',geography.arrows,digest);
    await click('#home');
    await click('#trade');
    await txt('#counts','9,334');await txt('#coverage','80.55%');
    await click('#world [data-i="37"] circle:last-child');
    await p.selectOption('#tradeDirection','in');await txt('#counts','73 条');
    await p.selectOption('#pickRoute','4261');
    await txt('#panel','75.24%');await txt('#panel','48.95%');
    await click('#panel [data-do^="s-pair:4261:"]');await count('[data-commodity]',72);
    await click('[data-do^="s-legacy:"]');
    await action('reverse');await txt('#panel','中国大陆 → 巴西');
    await action('pairList');await txt('#panel','67 种');
    await action('example:3');await action('good:106');await txt('#panel','3,092.25');
    await action('example:2');await p.selectOption('#tradeLimit','0');await txt('#counts','18,312 / 18,312');
    await p.selectOption('#tradeProduct','38');await txt('#counts','0 / 0');
    await action('example:1');await click('#simulate');await txt('#result','24.94%');
    await p.selectOption('#time','3');await txt('#result','12.78%');await click('#stop');
    await click('#trade');await search('中国大豆');await txt('#title','中国大陆 · 大豆');
    await p.selectOption('#tradeDirection','in');await action('tpage:1');
    await click('.tradeRow');await txt('#panel','两地的贸易份额');
    await click('#explore');await txt('#title','全球生产网络');
    await click('[data-case="0"]');await txt('#panel','I4732');
    await action('tradeNode:4731');await txt('#title','中国大陆 · 大豆');
    const tradeCsv=await download('[data-do="tradeCsv"]');
    assert.equal(tradeCsv.trim().split('\n').length,1+await p.evaluate(()=>market.routes.length));
    await svg();
    await click('#atlas');
    await p.locator('#supplyQuick button').nth(1).click();
    await txt('#title','乌克兰 → 葡萄牙 · 玉米');
    await click('#simulate');await txt('#result','24.94%');
    await click('#atlas');await count('.s-arc',336);
    await p.locator('#supplyQuick button').nth(2).click();
    await txt('#title','中国大陆 → 日本 · 豆粕');
    await txt('.s-current','16.71%');
    console.log('Legacy trade, production, simulator, quick paths and file exports passed.');
    for(const [width,height] of [[1280,720],[880,760],[390,844],[360,800]]){
      await p.setViewportSize({width,height});
      await click('#home');await click('#fit');await noOverflow();
      await click('#supplyQuick button');await txt('#title','巴西 → 中国大陆');
      await count('[data-commodity]',72);await noOverflow();
      await click('#sCenter');await click('#fit');
      await product(105);await txt('#title','豆油');await noOverflow();
    }
    await require('./qa_network.cjs')(p,url,output);
    assert.deepEqual(errors,[]);
    console.log('Responsive layout and offline browser checks passed.');
  } finally {
    await browser.close();
  }
}

verify().catch(e=>{console.error(e);process.exitCode=1});

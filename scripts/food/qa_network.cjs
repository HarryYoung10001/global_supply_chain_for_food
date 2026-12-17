'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

// Run from qa.cjs in its offline context, with page errors and requests monitored.
module.exports = async function verifyNetwork(p,url,output){
  await p.setViewportSize({width:1550,height:1010});
  await p.goto(url+'?check=network#network');
  await p.waitForSelector('body.network[data-ready=yes]');
  const check=async word=>assert.ok((await p.innerText('#panel')).includes(word),'Missing '+word);
  const act=s=>p.locator('[data-do="net-'+s+'"]').first().click();
  const search=async q=>{await p.fill('#q',q);await p.press('#q','Enter')};
  const shot=async label=>{
    await p.mouse.move(1,1);
    await p.waitForTimeout(100);
    await p.screenshot({path:path.join(output,'food_network_'+label+'.png')});
  };
  const save=async selector=>{
    const [download]=await Promise.all([p.waitForEvent('download'),p.click(selector)]);
    return fs.readFileSync(await download.path());
  };
  const position=async(i,j=null)=>{
    const coords=await p.evaluate(([i,j])=>{
      const a=positions.get(i),b=positions.get(j??i);
      return {x:tx+zoom*(a.x+b.x)/2,y:ty+zoom*(a.y+b.y)/2};
    },[i,j]);
    await p.click('#netCanvas',{position:coords});
  };
  const checkLayout=async()=>{
    assert.deepEqual(await p.evaluate(()=>{
      const keys=new Set([...positions.values()].map(q=>q.x+','+q.y));
      return [positions.size,keys.size,new Set([...positions.keys()].map(area)).size,
        [...positions].filter(([i])=>!ins[i].length&&!outs[i].length).length,
        src.every((i,e)=>positions.has(i)&&positions.has(dst[e])),
        lines.every(({u,v,e})=>src[e]===u&&dst[e]===v&&positions.get(u).big&&positions.get(v).big)];
    }),[27618,27618,186,9,true,true]);
  };
  await checkLayout();
  for(const s of ['P4467','49.98%','45.03%','6.85%','8.28%'])await check(s);
  await shot('interventions');
  const csv=(await save('[data-do="net-csv"]')).toString('utf8').trim().split(/\r?\n/);
  assert.equal(csv.length,24001);
  const sample=csv[4702].split(',');
  assert.equal(sample[6],'P4467');assert.equal(sample[10],'I4731');
  assert.ok(Math.abs(+sample[9]-.0684683019)<1e-10&&+sample[13]<1e-10);
  assert.equal(csv[18752].split(',')[9],'');
  assert.equal((await save('#save')).toString('ascii',1,4),'PNG');
  await position(2856,4731);await check('交付持续削减');
  await act('center');await checkLayout();
  assert.ok(await p.evaluate(()=>lines.some(({e})=>e===state.edge)));
  await p.click('#back');await check('交付持续削减');
  await position(28466);await check('P4467');
  await p.click('#netFlat');await checkLayout();
  await p.selectOption('#netEdges','all');
  assert.equal(await p.getAttribute('#netCanvas','data-edge-count'),'701053');
  await shot('all');
  for(const [s,n] of [['production','50508'],['trade','650545'],['focus','0']]){
    await p.selectOption('#netEdges',s);
    assert.equal(await p.getAttribute('#netCanvas','data-edge-count'),n);
  }
  await p.selectOption('#netArea','136');await check('波多黎各');await check('74 个节点');
  await p.selectOption('#netArea','37');await check('226 个节点');
  await position(28466);await check('P4467');
  await p.selectOption('#netRound','0');await check('49.98%');
  assert.equal(await p.evaluate(()=>Net.loss(4701)),0);
  await p.selectOption('#netRound','2');assert.ok(await p.evaluate(()=>Net.loss(4701)>0));
  await act('case:1');await check('24.94%');await checkLayout();
  await p.selectOption('#netRound','3');await check('12.78%');
  await act('case:2');await check('42.56%');await check('42.12%');await checkLayout();
  await act('case:3');await check('50.02%');await checkLayout();
  for(const s of ['47.67%','7.68%','6.49%'])await check(s);
  await act('paint');await check('另从美国调入');
  await shot('redirect');
  const diverted=(await save('[data-do="net-csv"]')).toString('utf8').trim().split(/\r?\n/);
  assert.deepEqual(diverted[4732].split(',').slice(-2),['I22857','0.1']);
  assert.ok(Math.abs(+diverted[4732].split(',')[13]-.47673719)<1e-8);
  await p.click('.netPolicy summary');await p.selectOption('#netShare','0');await act('redirect');
  assert.ok(await p.evaluate(()=>Net.shown.series.every((xs,t)=>xs.every((v,i)=>v===Net.primary.series[t][i]))));
  await p.click('.netPolicy summary');await p.selectOption('#netSupplier','22856');
  await p.selectOption('#netShare','10');await act('redirect');await check('47.67%');
  assert.ok(await p.evaluate(()=>Math.abs(Net.shown.series[0].reduce((s,v,i)=>s+v-Net.primary.series[0][i],0))<1e-5));
  await p.selectOption('#netRound','0');await check('41.17%');
  await p.click('#back');await check('42.56%');
  await act('clear');await search('中国大豆压榨');await check('P4467');
  await p.locator('#netCut').press('Home');await act('run:A');
  assert.ok(await p.evaluate(()=>Net.primary.series.every((xs,t)=>xs.every((v,i)=>v===base[t][i]))));
  await search('I18752');await check('塞内加尔');await check('没有记录');
  await search('P3');await check('P3');await p.locator('#netCut').press('End');await act('run:B');
  await check('工序产出 −100%');
  await search('I4732');await act('list:in:0');
  await p.locator('#netNeighbors [data-do^="net-edge:"]').first().click();await check('交付持续削减');
  await act('run:A');await check('交付 −100%');
  await search('P4438');await act('center');await checkLayout();
  await search('I4732');await act('center');await checkLayout();
  await p.click('#netFlat');await p.click('#atlas');assert.equal(await p.locator('.s-arc').count(),336);
  assert.ok(await p.isVisible('#home'));await p.click('#network');await check('I4732');
  await p.click('#simulate');await p.click('#network');await check('I4732');
  for(const [width,height] of [[1280,720],[880,760],[390,844],[360,800]]){
    await p.setViewportSize({width,height});await act('case:0');await p.click('#fit');
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'layout '+width);
    await p.click('#home');await p.click('#fit');
    await p.click('#netFlat');await p.selectOption('#netArea','37');await check('226 个节点');
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'country layout '+width);
  }
  console.log('Network layouts, edge counts, two-scenario comparisons, round changes, downloads and mobile screens passed.');
};

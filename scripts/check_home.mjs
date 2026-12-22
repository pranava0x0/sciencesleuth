// Browser checks using the runner's Chrome and Node; no package installation.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createServer} from 'node:http';
import {readFile, readdir, mkdtemp, rm} from 'node:fs/promises';
import {resolve, extname, join} from 'node:path';
import {tmpdir} from 'node:os';

const root = resolve('docs');
const mime = {'.html':'text/html', '.css':'text/css', '.js':'text/javascript',
  '.json':'application/json', '.svg':'image/svg+xml', '.png':'image/png', '.jpg':'image/jpeg'};
const server = createServer(async (req,res) => {
  const file = resolve(root, '.' + decodeURIComponent(new URL(req.url, 'http://localhost').pathname));
  if (file !== root && !file.startsWith(root + '/')) {res.writeHead(403).end();return;}
  try {if(file.endsWith('/data/dc-review-evidence.json'))await new Promise(r=>setTimeout(r,300));
    const path = file === root ? join(root,'index.html') : file;
    res.setHeader('Content-Type', mime[extname(path)] || 'application/octet-stream');
    res.end(await readFile(path));
  } catch {res.writeHead(404).end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const origin = 'http://127.0.0.1:' + server.address().port;
const profile = await mkdtemp(join(tmpdir(),'sleuth-browser-'));
const browser = spawn('google-chrome',['--headless=new','--no-sandbox','--disable-gpu',
  '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank']);
let socket;
try {
  const endpoint = await new Promise((resolve,reject)=>{
    let stderr='';
    const timer=setTimeout(()=>reject(Error('Chrome startup timeout')),45000);
    browser.stderr.on('data',b=>{stderr+=b.toString();const m=stderr.match(/DevTools listening on (ws:\/\/\S+)/);
      if(m){clearTimeout(timer);resolve(m[1]);}});
    browser.on('error',reject);
  });
  socket = new WebSocket(endpoint);
  await new Promise((r,j)=>{socket.addEventListener('open',r,{once:true});socket.addEventListener('error',j,{once:true});});
  let next=0;const pending=new Map();const errors=[];
  socket.addEventListener('message',event=>{
    const msg=JSON.parse(event.data);
    if(msg.id){const p=pending.get(msg.id);if(p){pending.delete(msg.id);msg.error?p.reject(Error(JSON.stringify(msg.error))):p.resolve(msg.result);}}
    if(msg.method==='Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.text);
  });
  const send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{
    const id=++next;pending.set(id,{resolve,reject});
    socket.send(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})}));
  });
  const {targetId}=await send('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await send('Target.attachToTarget',{targetId,flatten:true});
  const call=(m,p)=>send(m,p,sessionId);
  await call('Page.enable');await call('Runtime.enable');
  const evaluate=async expression=>{
    const r=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
    if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));
    return r.result.value;
  };
  for(const [width,height] of [[800,900],[375,812],[320,640],[1280,800]]) {
    await call('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<600});
    await call('Page.navigate',{url:origin+'/'});
    await evaluate("new Promise(resolve=>{const done=()=>{if(document.readyState==='complete')resolve();else setTimeout(done,50)};done()})");
    const count=await evaluate("document.querySelectorAll('#cases>article').length");
    assert.equal(count,15);
    assert.equal(await evaluate("document.querySelectorAll('#discovery-examples').length"),0);
    assert.equal(await evaluate("document.querySelectorAll('#ppp').length"),0);
    assert.equal(await evaluate("document.querySelectorAll('nav[aria-label=\"Main menu\"]').length"),1);
    assert.equal(await evaluate("document.querySelectorAll('.category-filters,#directory').length"),0);
    for(const category of ['spending','science','documents','all']){
      await evaluate("document.querySelector('.site-menu').open=true");
      if(category!=='all') await evaluate("document.querySelector('[data-subject=\""+category+"\"]').open=true");
      await evaluate("document.querySelector('.site-menu a[data-category=\""+category+"\"]').click()");
      const data=JSON.parse(await evaluate("JSON.stringify({width:innerWidth,scroll:document.documentElement.scrollWidth,shown:[...document.querySelectorAll('#cases>article,#other-investigations article')].filter(x=>!x.hidden).map(x=>x.dataset.category),current:document.querySelector('.site-menu a[aria-current=page]').dataset.category,otherOpen:document.querySelector('#other-investigations').open})"));
      assert.equal(data.width,width);assert.ok(data.scroll<=width+1,JSON.stringify(data));
      assert.equal(data.current,category);assert.ok(data.shown.length>0);
      if(category!=='all')assert.ok(data.shown.every(x=>x===category));
      if(category==='documents')assert.equal(data.otherOpen,true);
    }
    for(const category of ['spending','science','documents']){
      await evaluate("document.querySelector('.site-menu').open=true;document.querySelector('[data-subject=\""+category+"\"]>summary').click()");
      const bounds=await evaluate("(()=>{const r=document.querySelector('[data-subject=\""+category+"\"] .submenu').getBoundingClientRect();return {left:r.left,right:r.right}})()");
      assert.ok(bounds.left>=0&&bounds.right<=width+1,JSON.stringify(bounds));
      await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape'});
      await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape'});
      assert.equal(await evaluate("document.querySelector('[data-subject=\""+category+"\"]').open"),false);
    }
    if(width<1000)await evaluate("document.querySelector('.site-menu').open=false");
    const labels=await evaluate("[...document.querySelectorAll('.card-category')].map(x=>x.textContent)");
    assert.ok(labels.every(x=>!x.includes('·')));
    assert.ok(!['1','2'].includes(await evaluate("getComputedStyle(document.querySelector('.story>p:last-child')).webkitLineClamp")));
    await evaluate("document.querySelector('.site-menu').open=true;document.querySelector('.site-menu a').focus()");
    assert.notEqual(await evaluate("getComputedStyle(document.activeElement).outlineStyle"),'none');
    await evaluate("document.activeElement.blur();if(innerWidth<1000)document.querySelector('.site-menu').open=false");
    await evaluate("Promise.all([...document.images].filter(x=>!x.loading||x.getBoundingClientRect().top<innerHeight).map(x=>x.complete?Promise.resolve():new Promise(r=>{x.onload=r;x.onerror=r})))");
    console.log('BROWSER '+JSON.stringify({width,height,cards:count,filters:'passed',overflow:0}));
    if(width===375||width===1280){
      const shot=await call('Page.captureScreenshot',{format:'jpeg',quality:75});
      for(let i=0;i<shot.data.length;i+=16000)console.log('SHOT '+width+' '+i+' '+shot.data.slice(i,i+16000));
    }
  }
  assert.deepEqual(errors,[]);
  for (const width of [800,375,1280]) {
    await call('Emulation.setDeviceMetricsOverride',{width,height:812,deviceScaleFactor:1,mobile:false});
    for (const page of ['dc-review.html','federal.html','dc.html','dc-school-laptops.html','dc-case-studies.html','dc-fraud-methods.html']) {
      await call('Page.navigate',{url:origin+'/'+page});
      await evaluate("new Promise(resolve=>{const done=()=>document.readyState==='complete'?resolve():setTimeout(done,50);done()})");
      assert.equal(await evaluate("document.querySelectorAll('nav[aria-label=\"Main menu\"]').length"),1);
      assert.equal(await evaluate("document.querySelectorAll('.subject-menu').length"),3);
      assert.ok(await evaluate("document.querySelectorAll('main table').length")>0);
      assert.equal(await evaluate("document.querySelectorAll('details.auto').length"),0);
      if(page==='dc-review.html'){
        await evaluate("new Promise((resolve,reject)=>{const end=Date.now()+10000;const check=()=>{if(document.querySelector('#report-rows tr') && document.querySelector('#group-list .group'))resolve();else if(Date.now()>end)reject(Error('DC review data did not render'));else setTimeout(check,50)};check()})");
        assert.ok(await evaluate("document.querySelector('#all-groups-label').textContent.includes('flagged groups')"));
        const widths=await evaluate("([...document.querySelectorAll('.investigation-card:not(:has(>img))')].map(x=>({row:x.clientWidth,text:x.querySelector('div').clientWidth})))");
        assert.ok(widths.length>0);assert.ok(widths.every(x=>x.text>x.row*.85),JSON.stringify(widths));
        await evaluate("document.querySelector('.investigation-card[href=\"dc-fraud-methods.html\"]').scrollIntoView()");
        if(width!==800){
          const shot=await call('Page.captureScreenshot',{format:'jpeg',quality:75});
          for(let i=0;i<shot.data.length;i+=16000)console.log('CARD_SHOT '+width+' '+i+' '+shot.data.slice(i,i+16000));
        }
      }
      if(page==='federal.html'){
        assert.ok(await evaluate("([...document.querySelectorAll('.reading-section>h3')].some(h=>h.textContent==='What the purchasing terms say'))"));
        assert.ok(await evaluate("document.querySelectorAll('.page-jumps a').length")>=2);
      }
      if(page==='dc-fraud-methods.html'){
        assert.equal(await evaluate("document.querySelector('main h2').textContent"),'How do auditors look for fraud in spending records?');
        assert.equal(await evaluate("document.querySelectorAll('.case-examples>section').length"),7);
        await evaluate("document.querySelector('.case-examples').closest('details').open=true");
        const filter=await evaluate("document.querySelector('.table-search input')!==null");
        assert.ok(filter);
        await evaluate("(()=>{const input=document.querySelector('.table-search input');input.value='no-such-record-zzz';input.dispatchEvent(new Event('input'))})()");
        assert.ok(await evaluate("document.querySelector('.table-search output').textContent.startsWith('0 of ')"));
        await evaluate("(()=>{const input=document.querySelector('.table-search input');input.value='';input.dispatchEvent(new Event('input'));document.querySelector('#cases').scrollIntoView()})()");
        const shot=await call('Page.captureScreenshot',{format:'jpeg',quality:75});
        for(let i=0;i<shot.data.length;i+=16000)if(width!==800)console.log('READING_SHOT '+width+' '+i+' '+shot.data.slice(i,i+16000));
      }
      const dimensions=await evaluate("({width:innerWidth,scroll:document.documentElement.scrollWidth})");
      assert.ok(dimensions.scroll<=width+1,JSON.stringify({page,...dimensions}));
      if(page==='dc-school-laptops.html') {
        assert.equal(await evaluate("document.querySelectorAll('#itemized-prices tbody tr').length"),11);
        assert.equal(await evaluate("document.querySelectorAll('#quantity-reconciliation tbody tr').length"),17);
        assert.equal(await evaluate("document.querySelectorAll('#quantity-reconciliation table caption a').length"),2);
        assert.ok(await evaluate("document.querySelector('#itemized-prices').textContent.includes('$13,478,554.40')"));
        await evaluate("document.querySelector('#quantity-reconciliation').scrollIntoView()");
        await evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))");
        const caseShot=await call('Page.captureScreenshot',{format:'jpeg',quality:75});
        for(let i=0;i<caseShot.data.length;i+=16000)if(width!==800)console.log('CASE_SHOT '+width+' '+i+' '+caseShot.data.slice(i,i+16000));

      }
      console.log('CASE_BROWSER '+JSON.stringify({page,width,tables:'present',navigation:'one menu',overflow:0}));
    }
  }
  await call('Page.navigate',{url:origin+'/contributions.html'});
  await evaluate("new Promise(resolve=>{const done=()=>document.readyState==='complete'?resolve():setTimeout(done,50);done()})");
  // scripts/test_site_index.py checks that these entries match the pages on disk.
  const contributions=await evaluate("document.querySelectorAll('.contribution').length");
  assert.ok(contributions>0);
  assert.equal(await evaluate("document.querySelector('#contribution-count').textContent"),contributions+' investigations');
  await evaluate("(()=>{const input=document.querySelector('#find-contribution');input.value='K07833';input.dispatchEvent(new Event('input'));})()");
  assert.ok(await evaluate("document.querySelectorAll('.contribution:not([hidden])').length")>0);
  assert.ok(await evaluate("document.querySelectorAll('.contribution:not([hidden])').length")<contributions);
  assert.ok(await evaluate("document.documentElement.scrollWidth<=innerWidth+1"));
  for(const width of [800,375,1280]){
    await call('Emulation.setDeviceMetricsOverride',{width,height:812,deviceScaleFactor:1,mobile:width<600});
    await call('Page.navigate',{url:origin+'/dc-hardware-orders.html'});
    await evaluate("new Promise(resolve=>{const done=()=>document.readyState==='complete'?resolve():setTimeout(done,50);done()})");
    assert.equal(await evaluate("document.querySelectorAll('.hardware-order').length"),5);
    assert.ok(await evaluate("document.documentElement.scrollWidth<=innerWidth+1"));
    if(width!==800){
      const shot=await call('Page.captureScreenshot',{format:'jpeg',quality:75});
      for(let i=0;i<shot.data.length;i+=16000)console.log('HARDWARE_SHOT '+width+' '+i+' '+shot.data.slice(i,i+16000));
    }
  }
  // Also load the affected case page, whose optional measurements must render.
  await call('Page.navigate',{url:origin+'/kepler-two-more.html'});
  await evaluate("new Promise(resolve=>{const done=()=>document.readyState==='complete'?resolve():setTimeout(done,50);done()})");
  assert.ok(await evaluate("document.querySelectorAll('main').length")>0);
  assert.deepEqual(errors,[]);
} finally {
  socket?.close();browser.kill();server.close();
  await new Promise(r=>setTimeout(r,500));
  await rm(profile,{recursive:true,force:true}).catch(()=>{});
}
// Audit authored prose, leaving quotations and numerical records for contextual review.
for (const folder of ['docs','scripts']) {
  for(const name of await readdir(folder)){
    if(!(folder==='docs'?name.endsWith('.html'):name.endsWith('.py')))continue;
    const path=folder+'/'+name, text=await readFile(path,'utf8');
    for(const match of text.matchAll(/checked out|deep dive|our addition is a strict test|this one does|comprehensive|game.chang/gi))
      console.log('COPY '+JSON.stringify({path,phrase:match[0],context:text.slice(Math.max(0,match.index-90),match.index+130)}));
  }
}

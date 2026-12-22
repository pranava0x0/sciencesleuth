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
  try {const path = file === root ? join(root,'index.html') : file;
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
    const timer=setTimeout(()=>reject(Error('Chrome startup timeout')),15000);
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
    assert.equal(count,20); // DOM before screenshots.
    for(const category of ['spending','science','documents','all']){
      await evaluate("document.querySelector('[data-category=\""+category+"\"]').click()");
      const state=await evaluate("JSON.stringify({width:innerWidth,scroll:document.documentElement.scrollWidth,shown:[...document.querySelectorAll('#cases>article')].filter(x=>getComputedStyle(x).display!=='none').map(x=>x.dataset.category),pressed:document.querySelector('.category-filters [aria-pressed=true]').dataset.category})");
      const data=JSON.parse(state);
      assert.equal(data.width,width);assert.ok(data.scroll<=width+1,JSON.stringify(data));
      assert.equal(data.pressed,category);assert.ok(data.shown.length>0);
      if(category!=='all')assert.ok(data.shown.every(x=>x===category));
    }
    const layout=await evaluate("JSON.stringify({tabs:document.querySelector('.category-filters').getBoundingClientRect().top,intro:document.querySelector('.home-intro').getBoundingClientRect().top,labels:[...document.querySelectorAll('.card-category')].map(x=>x.textContent),clamp:getComputedStyle(document.querySelector('.story>p:last-child')).webkitLineClamp})");
    const data=JSON.parse(layout);assert.ok(data.tabs<data.intro);assert.ok(data.labels.every(x=>!x.includes('·')));
    assert.ok(!['1','2'].includes(data.clamp));
    // Clipped filters do not widen the page, so check their edges directly.
    assert.ok(await evaluate("[...document.querySelectorAll('.category-filters button')].every(b=>b.getBoundingClientRect().right<=innerWidth)"),'filter off screen at '+width);
    await evaluate("document.querySelector('.category-filters button').focus()");
    assert.notEqual(await evaluate("getComputedStyle(document.activeElement).outlineStyle"),'none');
    await evaluate("document.activeElement.blur()");
    await evaluate("Promise.all([...document.images].filter(x=>!x.loading||x.getBoundingClientRect().top<innerHeight).map(x=>x.complete?Promise.resolve():new Promise(r=>{x.onload=r;x.onerror=r})))");
    console.log('BROWSER '+JSON.stringify({width,height,cards:count,filters:'passed',overflow:0}));
    if(width===375||width===1280){
      const shot=await call('Page.captureScreenshot',{format:'jpeg',quality:75});
      for(let i=0;i<shot.data.length;i+=16000)console.log('SHOT '+width+' '+i+' '+shot.data.slice(i,i+16000));
    }
  }
  assert.deepEqual(errors,[]);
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

// Nimbus-7 Antarctic boundary replay. Node 20+ with no packages.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

export const root = new URL('../data/research/', import.meta.url);
export const file = new URL('ozone-seam.json', root);
const plan = new URL('ozone-seam-plan.md', root);
const planHash = '17ac496cb692890e81dd9618f64819421a5bce9703e007213da3cd3a3400bb37';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const years = [1987,1992];
const days = Array.from({length:8},(_,i)=>10+i);
const end = 27332;
const base = 'https://ozonewatch.gsfc.nasa.gov/data/nimbus7/';
const source = (year,day) => base+'Y'+year+'/L3_ozone_n7t_'+year+'10'+day+'.txt';

function validateHeader(header,year,day) {
  const doy = 1+(Date.UTC(year,9,day)-Date.UTC(year,0,1))/86400000;
  assert.equal(header.length,3);
  assert(header[0].startsWith('Day: '+doy+' Oct '+day+', '+year+' NIMBUS-7/TOMS '));
  assert.match(header[0],/\bOZONE\b.*\bV8\b/);
  assert.equal(header[1].replace(/ +/g,' '),'Longitudes: 288 bins centered on 179.375 W to 179.375 E (1.25 degree steps)');
  assert.equal(header[2].replace(/ +/g,' '),'Latitudes : 180 bins centered on 89.5 S to 89.5 N (1.00 degree steps)');
}

export function parse(raw,year,day) {
  assert.equal(raw.length,end+1);
  const lines = raw.toString('utf8').trimEnd().split('\n');
  assert.equal(lines.length,363);
  const header = lines.splice(0,3).map(s=>s.trim());
  validateHeader(header,year,day);
  const band = [];
  for (let i=0;i<30;i++) {
    const group = lines.splice(0,12).map(x=>x.trim()).join('');
    const match = /^([0-9]{864})\s+lat\s*=\s*(-\d+\.5)$/.exec(group);
    assert(match && Number(match[2])===i-89.5,'latitude or format');
    if (i>=10) band.push(match[1]);
  }
  return {url:source(year,day),sha256:sha(raw),header,band};
}

export async function acquire(windows=years,hash=planHash) {
  const maps = {};
  for (const year of windows) {
    maps[year] = [];
    for (const day of days) {
      const response = await fetch(source(year,day),{headers:{Range:'bytes=0-'+end},
        redirect:'error',signal:AbortSignal.timeout(15000)});
      if (response.status!==206 || response.headers.get('content-range')!=='bytes 0-27332/162783') {
        await response.body?.cancel();
        throw Error('Source range changed for '+year+'-10-'+day);
      }
      maps[year].push(parse(Buffer.from(await response.arrayBuffer()),year,day));
    }
  }
  return {credit:'NASA Goddard Space Flight Center, Ozone Watch. Nimbus-7/TOMS V8 Level 3.',
    retrieved:'2026-12-27',plan_sha256:hash,range:'bytes=0-27332',
    format:'SHA-256 covers each inclusive range only. Derived subset of 20 rows from 79.5 S to 60.5 S in 1 degree steps. Per row 288 three-digit Dobson units west to east, zero missing.',
    maps};
}

export function decode(record,year,day) {
  assert.equal(record.url,source(year,day));
  validateHeader(record.header,year,day);
  assert.match(record.sha256,/^[0-9a-f]{64}$/);
  assert.equal(record.band.length,20);
  return record.band.map(row=>{
    assert.match(row,/^\d{864}$/);
    return row.match(/.../g).map(Number);
  });
}

export function transition(a,b,east) {
  const west = (east+287)%288;
  let n=0,s2=0,f=0,r=0;
  for (let j=0;j<20;j++) {
    const w0=a[j][west],e0=a[j][east],w1=b[j][west],e1=b[j][east];
    if (Math.min(w0,e0,w1,e1)<=0) continue;
    n++;
    s2+=Math.abs(w0-e0)+Math.abs(w1-e1);
    f+=Math.abs(e0-w1);
    r+=Math.abs(w0-e1);
  }
  return {n,s2,f,r};
}

// Common multiple for all permitted row counts. Compare means exactly, even across ties.
const scale=232792560;
export function summarize(daily) {
  const kept=daily.filter(t=>t.n>=12);
  const totals = [0,0,0];
  for (const {n,s2,f,r} of kept) {
    const k=scale/n;
    totals[0]+=s2*k;
    totals[1]+=2*f*k;
    totals[2]+=2*r*k;
  }
  const m=kept.length;
  const [same,forward,reverse] = totals.map(v=>m?v/(2*scale*m):null);
  const gain=totals[0]-totals[1];
  return {daily,m,same,forward,reverse,gain,score:m?gain/(2*scale*m):null,
          wins:kept.filter(t=>2*t.f<t.s2 && t.f<t.r).length};
}

export function scan(grids) {
  assert.equal(grids.length,8);
  const columns=Array.from({length:288},(_,east)=>({
    east,...summarize(grids.slice(1).map((b,i)=>transition(grids[i],b,east)))
  }));
  const ranking=columns.filter(x=>x.m>=5).sort((a,b)=>b.gain*a.m-a.gain*b.m);
  return {columns,ranking};
}

export function grade({columns,ranking}) {
  const wrap=columns[0];
  const valid=wrap.daily.filter(d=>d.n>=12);
  const rank=wrap.m<5?null:1+ranking.filter(v=>v.gain*wrap.m>wrap.gain*v.m).length;
  const tied=rank===null?null:ranking.filter(v=>v.gain*wrap.m===wrap.gain*v.m).length;
  const rival=ranking.find(v=>v.east!==0);
  const eligible=ranking.length;
  const pass=eligible>=260 && rank===1 && tied===1 && wrap.score>0 &&
             wrap.forward<wrap.reverse && 2*wrap.wins>wrap.m;
  return {pass,eligible,rank,tied,wrap,rival,
          margin:rank && rival?wrap.score-rival.score:null,
          omit:valid.map((d,i)=>summarize(valid.filter((_,j)=>i!==j)).score)};
}

export function analyze(data) {
  assert.equal(data.plan_sha256,planHash);
  assert.deepEqual(Object.keys(data.maps),years.map(String));
  return Object.fromEntries(years.map(year=>{
    const records=data.maps[year];
    assert.equal(records.length,8);
    const grids=records.map((record,i)=>decode(record,year,days[i]));
    const result=scan(grids);
    return [year,{grade:grade(result),columns:result.columns}];
  }));
}

const followYears=[1984,1990];
const orderHash='96d7fcb0a5b383b1c0419dd89b9293d835fe7abbfaad665ef2b32c0e1ddc445b';
const orderFile=new URL('ozone-order.json',root);
const orderPlan=new URL('ozone-order-plan.md',root);
export const mix=[5,1,7,3,0,6,2,4];

export function edges(grids,east) {
  return grids.map(grid=>({
    E:grid.map(row=>row[east]), W:grid.map(row=>row[(east+287)%288])
  }));
}

export function linkMatrix(strips) {
  assert.equal(strips.length,8);
  const costs=new Float64Array(64);
  let minimum=20;
  for (let i=0;i<8;i++) for (let j=0;j<8;j++) {
    if (i===j) continue;
    let sum=0,n=0;
    for (let k=0;k<20;k++) {
      const a=strips[i].E[k],b=strips[j].W[k];
      if (a>0 && b>0) {sum+=Math.abs(a-b); n++;}
    }
    if (n<12) return null;
    minimum=Math.min(n,minimum);
    costs[8*i+j]=sum*(scale/n);
  }
  return {costs,minimum};
}

function allOrders() {
  const pool=[];
  function walk(order,used) {
    if (order.length===8) {pool.push(order);return;}
    for (let i=0;i<8;i++) if (!(used & (1<<i))) walk([...order,i],used | (1<<i));
  }
  walk([],0);
  return pool;
}
const orders=allOrders();
function cost(order,costs) {
  let total=0;
  for (let k=1;k<8;k++) total+=costs[8*order[k-1]+order[k]];
  return total;
}

// No date key reaches this search. All paths are open and span all eight strips.
export function solve(costs) {
  let first=Infinity,second=Infinity,best,runner;
  for (const path of orders) {
    const v=cost(path,costs);
    if (v<first) {
      second=first; runner=best; first=v; best=path;
    } else if (v<second) {
      second=v; runner=path;
    }
  }
  return {best,runner,first:first/scale,second:second/scale,unique:first!==second};
}

export function evaluate(strips,key) {
  const matrix=linkMatrix(strips);
  if (!matrix) return null;
  const {costs,minimum}=matrix;
  const fit=solve(costs);
  const truth=cost(key,costs);
  let rank=1,ties=0;
  for (const path of orders) {
    const score=cost(path,costs);
    if (score<truth) rank++;
    if (score===truth) ties++;
  }
  const directed=fit.best.slice(1).filter((b,k)=>key.indexOf(b)===key.indexOf(fit.best[k])+1).length;
  return {...fit,rank,ties,minimum,directed,trueCost:truth/scale,hit:rank===1 && ties===1};
}

export function reconstruct(data) {
  assert.equal(data.plan_sha256,orderHash);
  assert.deepEqual(Object.keys(data.maps),followYears.map(String));
  const runs={};
  for (const year of followYears) {
    assert.equal(data.maps[year].length,8);
    const grids=mix.map(i=>decode(data.maps[year][i],year,days[i]));
    const key=days.map((_,i)=>mix.indexOf(i));
    const results=Array.from({length:288},(_,i)=>evaluate(edges(grids,i),key));
    const wrap=results[0],controls=results.slice(1).filter(Boolean);
    const hits=controls.filter(v=>v.hit).length;
    const strips=edges(grids,0);
    const reverse=linkMatrix(strips.map(({W,E})=>({W:E,E:W})));
    if (wrap?.unique) assert.deepEqual(solve(reverse.costs).best,[...wrap.best].reverse());
    runs[year]={pass:!!wrap?.hit && controls.length>=260 && hits*20<controls.length,
                eligible:controls.length,hits,wrap,results};
  }
  return runs;
}

export function load() {
  const checks=[[plan,planHash],[orderPlan,orderHash],
    [file,'1647d0688339a6fc6be2d79b55f2b8843aaf97a504ecbc888e126755aeef2f83'],
    [orderFile,'fa0f7e4eae8705d9ee87dfb1083de7bbb7eea2d2f3c4c47014c75d3b40fc8d22']];
  for(const [url,expected] of checks) assert.equal(sha(readFileSync(url)),expected,url.pathname);
  return [file,orderFile].map(url=>JSON.parse(readFileSync(url,'utf8')));
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const [primary,extra]=load();
  if (process.argv.includes('--live')) {
    for(const [list,hash,archive] of [[years,planHash,primary],[followYears,orderHash,extra]]) {
      const fresh=await acquire(list,hash);
      assert.equal(sha(JSON.stringify(fresh)),sha(JSON.stringify(archive)),'live source changed');
    }
    console.error('32 NASA header and grid ranges matched');
  }
  const scanRuns=analyze(primary),orderRuns=reconstruct(extra);
  if (!process.argv.includes('--full')) {
    for (const run of Object.values(scanRuns)) delete run.columns;
    for (const run of Object.values(orderRuns)) delete run.results;
  }
  console.log(JSON.stringify({mix,scanRuns,orderRuns},null,2));
}

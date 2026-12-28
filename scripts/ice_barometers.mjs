// Read AMRDC's public catalog and January station files in memory. Node 20+.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const root=new URL('../data/research/',import.meta.url);
export const file=new URL('ice-barometers.json',root);
const plan=new URL('ice-barometers-plan.md',root);
const planHash='04bbfe6037e556d4c083c8ffb3c2ab3e38d9ab69410cff1fe4d32cee2b779dc7';
export const sha=raw=>createHash('sha256').update(raw).digest('hex');
const host='https://amrdcdata.ssec.wisc.edu';
const query='title:"Automatic Weather Station" AND title:2022 AND title:"quality-controlled"';
const url=host+'/api/3/action/package_search?rows=70&q='+encodeURIComponent(query);
export const regions={North:['mla','pos'],McMurdo:['fer','lda'],Shelf:['gil','ema']};
export const refs=Object.values(regions).flat();
export const predicted={wtl:'North',wti:'McMurdo',wfd:'McMurdo',wdb:'McMurdo',vto:'Shelf'};
export const targets=Object.keys(predicted);
const selected=[...targets,...refs];

async function request(link,size,partial=false) {
  const r=await fetch(link,{headers:partial?{Range:'bytes=0-159'}:{},
    signal:AbortSignal.timeout(18000),redirect:'error'});
  if(r.status!==(partial?206:200)) {
    await r.body?.cancel();
    throw Error('Unexpected source status '+r.status);
  }
  if(partial) assert.equal(r.headers.get('content-range'),'bytes 0-159/'+size);
  const limit=partial?160:size;
  const parts=[];
  let n=0;
  for await(const chunk of r.body) {
    n+=chunk.length;
    assert(n<=limit,'oversize response');
    parts.push(chunk);
  }
  assert(n>0 && (link.startsWith(host+'/api/') || n===limit),'short response');
  return Buffer.concat(parts);
}

export function catalog(raw) {
  const {success,result}=JSON.parse(raw);
  assert(success && result.count===49 && result.results.length===49,'cohort changed');
  const rows={},excluded=[];
  for(const d of result.results) {
    const month=d.resources.filter(f=>/^10min-...202201q10\.txt$/.test(f.name));
    if(!month.length){excluded.push(d.name); continue;}
    assert.equal(month.length,1);
    const [f]=month;
    const code=f.name.slice(6,9);
    assert.match(code,/^[a-z0-9]{3}$/);
    assert(!(code in rows) && d.license_id==='CC-BY-4.0' && !d.private);
    assert(f.url.startsWith(host+'/dataset/') && f.url.endsWith('/download/'+f.name));
    assert.match(f.url,/^https:\/\/[a-z.]+\/dataset\/[0-9a-f-]+\/resource\/[0-9a-f-]+\/download\/[a-z0-9.-]+$/);
    assert(f.size>0 && f.size<=280000);
    const extras=Object.fromEntries(d.extras.map(v=>[v.key,v.value]));
    const point=JSON.parse(extras.spatial);
    assert.equal(point.type,'Point');
    const [lon,lat]=point.coordinates;
    assert(lat<0 && lat>=-90 && Math.abs(lon)<=180);
    assert.match(extras.identifier,/^https:\/\/doi.org\/10\.48567\/[a-z0-9-]+$/);
    rows[code]={name:d.title.split(' Automatic Weather Station')[0],doi:extras.identifier,
      package:host+'/dataset/'+d.name,geo:[lat,lon],url:f.url,bytes:f.size};
  }
  assert.deepEqual(excluded,['dismal-island-automatic-weather-station-2022-quality-controlled-observational-data']);
  assert.equal(Object.keys(rows).length,48);
  return Object.fromEntries(Object.keys(rows).sort().map(k=>[k,rows[k]]));
}

export function header(bytes,code,year=2022) {
  const [a,b]=bytes.toString('ascii').split(/\r?\n/);
  assert(a.startsWith('Year: '+year));
  const id=/^Year:\s*\d{4}\s+Month:\s*01\s+ID:\s*(\w+)\s+(?:ARGOS:.*)?Name:\s*(.+)$/.exec(a);
  assert(id && id[1].toLowerCase()===code,'file identity '+code);
  const m=/^Lat:\s*([\d.]+)S\s+Lon:\s*([\d.]+)([EW])\s+Elev:/.exec(b);
  assert(m && +m[1]<=90 && +m[2]<=180,'header '+code);
  return {label:id[2].trim(),position:[-Number(m[1]),Number(m[2])*(m[3]==='W'?-1:1)]};
}

export function extract(bytes,code) {
  const slots=Array.from({length:124},()=>[]);
  for(const line of bytes.toString('ascii').trimEnd().split('\n').slice(2)) {
    const fields=line.trim().split(/\s+/);
    const [y,j,m,d,hhmm,,p]=fields.map(Number);
    assert(fields.length===11 && y===2022 && m===1 && j===d && d>=1 && d<=31 &&
      Number.isInteger(hhmm) && hhmm>=0 && hhmm<=2350 && hhmm%100<60 && hhmm%10===0,
      'malformed row '+code);
    if(hhmm%600!==0) continue;
    assert(Number.isFinite(p) && p>0 && p<1200,'pressure '+code);
    slots[4*(d-1)+hhmm/600].push(p);
  }
  return slots.map(a=>a.length>1?'duplicate':a.length===0?null:a[0]);
}

export async function acquire() {
  const rows=catalog(await request(url,2000000));
  for(const [code,row] of Object.entries(rows)){
    const full=selected.includes(code);
    const raw=await request(row.url,row.bytes,!full);
    Object.assign(row,header(raw,code),{read:raw.length,sha256:sha(raw)});
    if(full) row.pressure=extract(raw,code);
  }
  return {accessed:'2026-12-27',credit:'Antarctic Meteorological Research and Data Center, 2022. AMRDC Data Repository, CC BY 4.0.',
    license:'https://creativecommons.org/licenses/by/4.0/',query:url,plan_sha256:planHash,
    format:'Derived subset. Coordinates in degrees [latitude, east longitude]. GeoJSON reordered in geo. Position from January file header. SHA-256 covers read bytes from start of file, not the whole file unless read equals bytes. Pressure hPa at 00, 06, 12, 18 UTC each day of January 2022. 444.0 missing, null absent, duplicate excluded.',
    rows};
}

export function distance([a,b],[c,d]) {
  const rad=Math.PI/180;
  const h=Math.sin(rad*(a-c)/2)**2+Math.cos(a*rad)*Math.cos(c*rad)*Math.sin(rad*(b-d)/2)**2;
  return 12742*Math.asin(Math.sqrt(Math.min(1,h)));
}

function nearest(p,rows) {
  const matches=refs.map(code=>({code,km:distance(p,rows[code].position)}))
    .sort((a,b)=>a.km-b.km);
  const area=Object.keys(regions).find(k=>regions[k].includes(matches[0].code));
  return {area,...matches[0]};
}

const valid=p=>Number.isFinite(p) && p!==444;
export function changes(series) {
  return series.slice(1).map((v,i)=>valid(v) && valid(series[i]) ?
    Math.round(10*v)-Math.round(10*series[i]) : null);
}
const mean=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;

export function correlation(x,y,lag=0) {
  const indices=x.map((_,i)=>i).filter(i=>Number.isFinite(x[i]) && Number.isFinite(y[i+lag]));
  const n=indices.length;
  if(n<40) return {n,r:null};
  const u=mean(indices.map(i=>x[i])),v=mean(indices.map(i=>y[i+lag]));
  let xx=0,xy=0,yy=0;
  for(const i of indices){
    const a=x[i]-u,b=y[i+lag]-v;
    xx+=a*a;
    xy+=a*b;
    yy+=b*b;
  }
  return {n,r:xx && yy ? xy/Math.sqrt(xx*yy) : null};
}

export function scores(delta,k,lag=0) {
  const byRef=Object.fromEntries(refs.map(i=>[i,correlation(delta[k],delta[i],lag)]));
  const areas=Object.fromEntries(Object.entries(regions).map(([a,codes])=>
    [a,mean(codes.map(i=>byRef[i].r).filter(Number.isFinite))]));
  const ranked=Object.keys(areas).sort((x,y)=>areas[y]-areas[x]);
  const eligible=Object.values(areas).every(Number.isFinite);
  const winner=eligible && areas[ranked[0]]>areas[ranked[1]] ? ranked[0] : null;
  return {byRef,areas,eligible,winner};
}

export function windowTest(rows,first) {
  const raw={},delta={},residual={};
  for(const code of selected){
    const p=rows[code].pressure;
    assert.equal(p.length,124);
    raw[code]=p.slice(4*(first-1),4*(first+13));
    assert.equal(raw[code].length,56);
    delta[code]=changes(raw[code]);
  }
  const common=delta.fer.map((_,i)=>{
    const set=refs.map(r=>delta[r][i]);
    return set.every(Number.isFinite)?mean(set):null;
  });
  for(const k of selected) residual[k]=delta[k].map((v,i)=>
    Number.isFinite(v) && Number.isFinite(common[i]) ? v-common[i]:null);
  const point=nearest(rows.wtl.geo,rows);
  const cases={};
  for(const k of targets) {
    const base=scores(delta,k),later=scores(delta,k,4),adjusted=scores(residual,k);
    const copies=selected.filter(i=>i!==k && raw[k].every((v,j)=>raw[i][j]===v));
    const disqualified=copies.some(i=>refs.includes(i) && Number.isFinite(base.byRef[i].r));
    cases[k]={base,later,adjusted,copies,disqualified,missing:raw[k].filter(x=>!valid(x)).length};
  }
  const matches=(k,mode)=>!cases[k].disqualified && cases[k][mode].winner===predicted[k];
  const hits=targets.filter(k=>matches(k,'base'));
  const catalogHits=targets.filter(k=>!cases[k].disqualified && cases[k].base.winner===point.area);
  const joint=targets.filter(k=>!cases[k].disqualified && cases[k].base.eligible && cases[k].later.eligible);
  const areaMean=mode=>mean(joint.map(k=>cases[k][mode].areas[predicted[k]]));
  const now=areaMean('base'),later=areaMean('later');
  const pass=hits.length>=4 && hits.includes('wtl') && hits.filter(k=>predicted[k]==='McMurdo').length>=2
    && hits.length>catalogHits.length && joint.length>=4 && now>later;
  return {first,pass,hits,catalogHits,joint,now,later,commonCount:common.filter(Number.isFinite).length,
          adjustedHits:targets.filter(k=>matches(k,'adjusted')),cases};
}

export function analyze({rows}) {
  assert.equal(Object.keys(rows).length,48);
  const shared=rows.wtl.geo;
  assert.deepEqual(shared,[-84.429,-171.477]);
  assert.deepEqual(Object.keys(rows).filter(k=>distance(rows[k].geo,shared)===0).sort(),[...targets].sort());
  const locations=Object.entries(rows).map(([code,r])=>({code,km:distance(r.geo,r.position)}))
    .sort((a,b)=>b.km-a.km);
  return {locations,over50:locations.filter(v=>v.km>50).length,point:nearest(shared,rows),
    headers:Object.fromEntries(targets.map(k=>[k,nearest(rows[k].position,rows)])),
    windows:[1,18].map(start=>windowTest(rows,start))};
}

export function load() {
  const raw=readFileSync(file);
  assert.equal(sha(readFileSync(plan)),planHash);
  assert.equal(sha(raw),'8a5a4c6b90a1e2cc88c72663c6c7212f1afee3b2ae47c0d59ba87d1470a2f419');
  const data=JSON.parse(raw);
  assert.equal(data.plan_sha256,planHash);
  return data;
}

const yearPlanHash='0e103c0c9fd2e2fc45f48cd3f627d76a7da0260919af9eef7e7b551bf41ebb14';
export const yearFile=new URL('ice-barometers-years.json',root);
export async function neighbors({rows}) {
  const samples={};
  for(const year of [2021,2023]){
    const names=JSON.parse(await request(url.replace('2022',year)+'&fl=name,license_id',30000));
    assert(names.success && names.result.count===names.result.results.length);
    samples[year]={};
    for(const code of selected){
      const pkg=rows[code].package.replace('2022',year);
      const slug=pkg.split('/').pop();
      const matches=names.result.results.filter(d=>d.name===slug);
      if(matches.length!==1){samples[year][code]=null;continue;}
      const {result:d}=JSON.parse(await request(host+'/api/3/action/package_show?id='+slug,120000));
      assert(d.name===slug && d.license_id==='CC-BY-4.0' && !d.private);
      const jan=d.resources.filter(x=>x.name==='10min-'+code+year+'01q10.txt');
      if(jan.length!==1){samples[year][code]=null;continue;}
      const [f]=jan;
      assert(f.url.startsWith(host+'/dataset/') && f.url.endsWith('/download/'+f.name));
      assert.match(f.url,/^https:\/\/[a-z.]+\/dataset\/[0-9a-f-]+\/resource\/[0-9a-f-]+\/download\/[a-z0-9.-]+$/);
      const extras=Object.fromEntries(d.extras.map(v=>[v.key,v.value]));
      const geo=JSON.parse(extras.spatial);
      assert.equal(geo.type,'Point');
      assert.match(extras.identifier,/^https:\/\/doi.org\/10\.48567\/[a-z0-9-]+$/);
      const raw=await request(f.url,f.size,true);
      samples[year][code]={package:pkg,doi:extras.identifier,url:f.url,bytes:f.size,
        geo:[geo.coordinates[1],geo.coordinates[0]],...header(raw,code,year),sha256:sha(raw)};
    }
  }
  return {accessed:'2026-12-27',credit:'Antarctic Meteorological Research and Data Center, 2021 and 2023. AMRDC Data Repository, CC BY 4.0.',
    license:'https://creativecommons.org/licenses/by/4.0/',plan_sha256:yearPlanHash,
    format:'Derived metadata. Coordinates in degrees [latitude, east longitude]. GeoJSON reordered in geo. Position from January file header. SHA-256 covers bytes 0-159 inclusive. Null if unavailable.',samples};
}

export function checkYears({rows},{samples}) {
  const shared=rows.wtl.geo;
  const result={};
  for(const [year,sites] of Object.entries(samples)){
    const cases={};
    for(const k of selected) {
      const site=sites[k];
      if(!site){cases[k]=null;continue;}
      const offset=distance(site.geo,site.position);
      const own=distance(rows[k].position,site.position);
      const remote=distance(shared,site.position);
      const rivals=targets.filter(t=>t!==k && sites[t]).map(t=>distance(rows[k].position,sites[t].position));
      cases[k]={offset,own,remote,identical:distance(shared,site.geo)===0,
        ...(targets.includes(k)?{others:rivals.length,closest:own<Math.min(...rivals),
          tie:rivals.includes(own)}:{})};
    }
    result[year]=cases;
  }
  const meets=k=>Object.values(result).every(y=>y[k] && y[k].own<=50 &&
    (!targets.includes(k) || y[k].remote>50));
  const hits=targets.filter(meets),controls=refs.filter(meets);
  return {result,hits,controls,pass:hits.length>=4 && controls.length>=4};
}

export function loadYears(){
  const raw=readFileSync(yearFile);
  assert.equal(sha(raw),'3d1248ff9e04a2cccb0b5efb32d81b6e4949dd499f4637206d1432f190a5dfeb');
  assert.equal(sha(readFileSync(new URL('ice-barometers-years-plan.md',root))),yearPlanHash);
  const data=JSON.parse(raw);
  assert.equal(data.plan_sha256,yearPlanHash);
  return data;
}

export const history='https://noaa-isd-pds.s3.amazonaws.com/isd-history.csv';
export async function verifyWhitlock(){
  const r=await fetch(history,{headers:{Range:'bytes=2400000-2499999'},signal:AbortSignal.timeout(15000)});
  assert.equal(r.status,206);
  assert(r.headers.get('content-range').startsWith('bytes 2400000-2499999/'));
  const raw=Buffer.from(await r.arrayBuffer());
  assert.equal(sha(raw),'224fe8c3ce51fa3bfa1273978fd978a843044afac27d60adca16c3ba4a35e8ea');
  assert(raw.toString().includes('"898650","99999","WHITLOCK","AY","","","-76.133","+168.383","+0274.0","19900501","20211109"'));
}

export function diagnostics({rows}){
  const pairs=[];
  for(const [i,k] of targets.entries()){
    for(const j of targets.slice(i+1))pairs.push({k,j,km:distance(rows[k].position,rows[j].position)});
  }
  const [a,b]=rows.vto.position;
  const vito=[a,a-.004].map(lat=>({lat,fer:distance([lat,b],rows.fer.position),
                                    gil:distance([lat,b],rows.gil.position)}));
  const whitlock=[-76.133,168.383];
  return {pairs,vito,historyToHeader:distance(whitlock,rows.wtl.position),
          historyToCatalog:distance(whitlock,rows.wtl.geo)};
}

export function chart({rows},{samples}){
  return Object.fromEntries([2021,2022,2023].map(year=>{
    const set=year===2022?rows:samples[year];
    return [year,Object.fromEntries(targets.map(k=>{
      const r=set[k];
      assert.deepEqual(r.geo,rows.wtl.geo);
      return [k,{position:r.position,km:distance(r.geo,r.position).toFixed(1)}];
    }))];
  }));
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const data=load(),years=loadYears();
  if(process.argv.includes('--live')){
    assert.equal(sha(JSON.stringify(await acquire())),sha(JSON.stringify(data)),'source change');
    assert.equal(sha(JSON.stringify(await neighbors(data))),sha(JSON.stringify(years)),'neighbor change');
    await verifyWhitlock();
    console.error('AMRDC metadata and 70 headers matched (11 full files, 59 first-160-byte prefixes). NOAA history bytes 2400000–2499999 matched.');
  }
  const result=analyze(data);
  result.followup=checkYears(data,years);
  result.exploratory=diagnostics(data);
  if(!process.argv.includes('--full')){
    for(const w of result.windows) delete w.cases;
    delete result.followup.result;
    result.locations=result.locations.filter(x=>x.km>50);
  }
  console.log(JSON.stringify(result,null,2));
}

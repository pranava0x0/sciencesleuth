'use strict';
// Read-only, bounded replay. No waveform files, credentials or external libraries.
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {checkpoint, decode, PRE, MINUTES} = require('./sensor-rerun');
const {lat, lon, stations} = require('../sensor-rerun/tracy.json');
const target = [lat, lon];
const iso = ms => new Date(ms).toISOString().slice(0,19);
const sha = data => createHash('sha256').update(data).digest('hex');
const service = 'https://service.earthscope.org/fdsnws/';
function get(url) {
  const data = execFileSync('curl', ['-qfsS','--max-time','25','--max-filesize','400000',url],
                            {maxBuffer: 400000});
  return {data, receipt: {url, bytes:data.length, sha256:sha(data)}};
}

function windowAt(t) {
  const traces = {}, records = [];
  for (const [id] of stations) {
    const [net, sta] = id.split('.');
    const start = t - PRE * 1000;
    const {data,receipt} = get(service + 'dataselect/1/query?net=' + net +
      '&sta=' + sta + '&loc=--&cha=LH?&starttime=' + iso(start) + '&endtime=' + iso(t+1799000));
    const channels = decode(data.buffer.slice(data.byteOffset,data.byteOffset+data.length),start,PRE+1800);
    const xyz = ['|Z','|N','|E'].map(key => channels[key]);
    traces[id] = xyz;
    const counts = xyz.map(x => x?.filter(Number.isFinite).length || 0);
    records.push({id, ...receipt, counts});
  }
  return {center:iso(t)+'Z',records,checks:MINUTES.map(m=>checkpoint(stations,traces,target,m))};
}

const HEADER = '#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName';
const BEGIN = '2026-01-01T00:00:00.000Z', END = '2026-04-01T00:00:00.000Z';

function parseCatalog(text) {
  const lines = text.replace(/\r?\n$/, '').split(/\r?\n/);
  if (lines.shift() !== HEADER || !lines.length) throw Error('missing or invalid USGS catalog');
  const ids = new Set();
  let previous = BEGIN;
  return lines.map((line, i) => {
    const fields = line.split('|');
    const [id,raw,y,x,depth,,,,,,mag] = fields;
    const time = raw + 'Z';
    const invalid = () => { throw Error('invalid USGS catalog row ' + (i+2)); };
    if (fields.length !== 13 || !fields.every(f => f.trim()) ||
        !/^[a-z0-9_-]+$/i.test(id) || ids.has(id) ||
        !Number.isFinite(Date.parse(time)) || new Date(time).toISOString() !== time ||
        time < previous || time > END ||
        ![y,x,depth,mag].every(v => /^-?\d+(?:\.\d+)?$/.test(v) && Number.isFinite(+v)) ||
        Math.abs(+y)>90 || Math.abs(+x)>180 || +mag<5.3 || +mag>7.5) invalid();
    ids.add(id);
    previous = time;
    const rad = Math.PI/180;
    const cosine = Math.sin(lat*rad)*Math.sin(y*rad)+
      Math.cos(lat*rad)*Math.cos(y*rad)*Math.cos((lon-x)*rad);
    const km = 6371*Math.acos(Math.max(-1, Math.min(1, cosine)));
    return {id,time,lat:+y,lon:+x,mag:+mag,km};
  }).filter(e=>e.km>=50 && e.km<=1500 && e.time<END);
}

function pilot() {
  const catalog = get('https://earthquake.usgs.gov/fdsnws/event/1/query?format=text' +
    '&starttime=2026-01-01&endtime=2026-04-01&minmagnitude=5.3&maxmagnitude=7.5' +
    '&latitude=57.85&longitude=-133.07&maxradiuskm=1500&orderby=time-asc');
  const candidates = parseCatalog(catalog.data.toString());
  const months = ['2026-01','2026-02','2026-03'].map(month=>{
    const event = candidates.find(e=>e.time.startsWith(month));
    if (!event) return {month,reason:'no qualifying origin'};
    const t = Math.floor(Date.parse(event.time)/1000)*1000;
    const prior = windowAt(t-86400000), sequence = windowAt(t);
    const a = prior.checks.at(-1), b = sequence.checks.at(-1);
    const paired = a.p && b.p && a.ids.length===stations.length && b.ids.length===stations.length;
    return {month,id:event.id,prior,sequence,delta30_db:paired?+(b.p.db-a.p.db).toFixed(2):null};
  });
  console.log(JSON.stringify({catalog:catalog.receipt,target,candidates,months},null,2));
}

module.exports = {parseCatalog};
if (require.main === module) pilot();

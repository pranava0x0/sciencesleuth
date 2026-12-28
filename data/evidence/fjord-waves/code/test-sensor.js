'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {checkpoint, PRE, MINUTES} = require('./sensor-rerun');
const plan = Array.from({length: 6}, (_, i) => ['S'+i, 58 + i/20, -133]);
const target = [57.85, -133];
function fixture(n=3) {
  return Object.fromEntries(plan.slice(0,n).map(([id],j) => [id,
    [0,1,2].map(k => Float64Array.from({length: PRE+2400}, (_,i) =>
      Math.sin(i*i*0.031+j) + Math.cos(i*1.723+k) + (i>=PRE ? 5*Math.sin(i*2*Math.PI/60) : 0)))]));
}

for (const minute of MINUTES) {
  test('exclusive checkpoint at '+minute+' minutes, both detectors', () => {
    const input = fixture();
    const end = PRE+60*minute;
    const shorter = Object.fromEntries(Object.entries(input).map(([id,c])=>[id,c.map(x=>x.slice(0,end))]));
    const expected = checkpoint(plan, shorter, target, minute);
    assert.equal(expected.p.count, 3);
    if (minute >= 15) assert.equal(expected.v.count, 3);
    assert.deepEqual(checkpoint(plan, input, target, minute), expected);
    for (const channels of Object.values(input)) {
      channels[0].fill(NaN,end);
      channels[1].fill(1e30,end);
      channels[2].fill(-1e30,end);
    }
    assert.deepEqual(checkpoint(plan, input, target, minute), expected);
    input.S0[0][end-1] = NaN;
    assert.equal(checkpoint(plan, input, target, minute).p, null);
  });
}

test('sparse, flat, absent or non-numeric prehistory cannot borrow later samples', () => {
  const input = fixture();
  const x = input.S0[0];
  x.fill(NaN, 99, PRE);
  assert.match(checkpoint(plan,input,target,15).reason, /insufficient pre/);
  x.fill(2,0,PRE);
  assert.equal(checkpoint(plan,input,target,30).p, null);
  input.S0[0] = Array(PRE+1800).fill(null);
  assert.equal(checkpoint(plan,input,target,30).p, null);
  delete input.S0;
  assert.equal(checkpoint(plan,input,target,30).p, null);
});

test('no replacement for a future gap, truncated channel or future-only station', () => {
  const input = fixture(6);
  const list = plan.slice(0,5).map(s=>s[0]);
  input.S0[0] = input.S0[0].slice(0,PRE+900);
  const early = checkpoint(plan,input,target,15);
  assert.deepEqual(early.ids,list);
  assert.ok(early.p);
  const late = checkpoint(plan,input,target,30);
  assert.deepEqual(late.ids,list);
  assert.equal(late.p,null);
  assert.equal(late.v,null);
  assert.match(late.reason,/incomplete checkpoint/);
  input.S0[0][0] = NaN;
  assert.deepEqual(checkpoint(plan,input,target,15).ids,plan.slice(1).map(s=>s[0]));
  assert.throws(()=>checkpoint([...plan,plan[0]],input,target,30), /duplicate/);
});

const {parseCatalog} = require('./tracy-pilot');
const {decode} = require('./sensor-rerun');
const header = '#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName';
const row = 'us7000rluk|2026-01-01T06:46:54.742|60.5362|-140.0494|5|us|us|us|us7000rluk|mww|5.7|us|111 km N of Yakutat, Alaska';
const second = 'us7000rlum|2026-01-01T06:54:58.529|60.5426|-140.1891|5|us|us|us|us7000rlum|mww|5.3|us|113 km NNW of Yakutat, Alaska';

test('valid USGS rows reproduce saved origins and separation', () => {
  const catalog = [header,row,second,''].join('\n');
  const saved = require('../tracy-pilot.json');
  assert.equal(require('node:crypto').createHash('sha256').update(catalog).digest('hex'),saved.catalog.sha256);
  const events = parseCatalog(catalog);
  assert.deepEqual(events,saved.candidates);
  assert.equal(Date.parse(events[1].time)-Date.parse(events[0].time),483787);
  assert.deepEqual(parseCatalog(header+'\n'+row.replace('60.5362|-140.0494','57.85|-133.07')),[]);
});

test('acquisition failures never become empty months', () => {
  for (const bad of ['', '<html>unavailable</html>',header,header+'\n',
                     header+'\n'+row.slice(0,40),header+'\n'+row+'\n'+second.slice(0,60),
                     header+'\n'+row+'\n'+row,header+'\n'+second+'\n'+row]) {
    assert.throws(()=>parseCatalog(bad),/catalog/);
  }
  for (const [from,to] of [['2026-01-01','2026-02-31'], ['2026','2025'], ['60.5362',''],
                           ['60.5362','91'], ['-140.0494','NaN'], ['5.7','5.7x'], ['5.7','8']]) {
    assert.throws(()=>parseCatalog(header+'\n'+row.replace(from,to)), /catalog/);
  }
});

// One synthetic 1 Hz miniSEED record with a signed fixed-header correction
// and a microsecond offset after blockette 1000.
function record(correction, applied=false, microseconds=0, little=false) {
  const buffer = new ArrayBuffer(256), view = new DataView(buffer);
  const field = (p,n) => view.setUint16(p,n,little);
  new Uint8Array(buffer).set(Buffer.from('000001D TEST   LHZAK'));
  field(20,2026); field(22,1);
  field(30,1); field(32,1); field(34,1);
  view.setUint8(36,applied?2:0);
  view.setUint8(39,2);
  view.setInt32(40,correction,little);
  field(44,64); field(46,48); field(48,1000); field(50,56);
  view.setUint8(52,3); view.setUint8(53,1); view.setUint8(54,8);
  field(56,1001); view.setInt8(61,microseconds);
  view.setInt32(64,42);
  return buffer;
}

test('apply signed correction exactly once, including at the exclusive end', () => {
  const start = Date.UTC(2026,0,1)-1000;
  const read = (...args) => Array.from(decode(record(...args),start,3)['|Z']);
  assert.deepEqual(read(10000),[NaN,NaN,42]);
  assert.deepEqual(read(-10000,false,0,true),[42,NaN,NaN]);
  assert.deepEqual(read(10000,true),[NaN,42,NaN]);
  assert.deepEqual(read(20000),[NaN,NaN,NaN]);
  assert.deepEqual(read(1,false,-100),[NaN,42,NaN]);
  assert.throws(()=>read(1),/off-grid/);
  assert.throws(()=>read(0,false,1),/off-grid/);
});

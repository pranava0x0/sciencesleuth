// Follow-up check of 23 Dec 2026 ("same place, ordinary days"). Ran in a browser tab on service.iris.edu.
// Needs ring.js (window.RING, with per-station spectra exposed as RING.core and RING.stat) and the
// split-half detector from second-detector.js (window.V, window of 21,600 s before the slide).
// load(S,t): fetch LH? miniSEED for stations S from t-6 h to t+4 h, remove mean, need >=50% data. S = [[NET.STA,lat,lon,km],...]
const both=(D,ll,at)=>{const X=RING.core(D,ll,at,21600);return {p:X.slice(0,7).map(x=>RING.stat(x)),v:[15,20,30,60,120,240].map(w=>V.win(D,ll,at,w)),X}};
// stations: nearest up to 5, 50-800 km (Dickson 2023: 1,300 km), networks AK AV US IU II DK GE KP CN AT TA UW, with data on the slide day
// ordinary days: same clock time, days 3..200 before (Karrat, Taan, Lamplugh topped up with days 16..200 after),
// first 60 having every one of the stations, never within 15 days after a listed wave
async function ordinary(o,t,at,PW,sign=-1,first=3){for(let d=first;o.bg.length<60&&d<=200;d++){const tt=t+sign*d*864e5;
  if(PW.some(p=>tt+144e5>p&&tt<p+15*864e5))continue;const [D,ll]=await load(o.S,tt);if(Object.keys(D).length<o.S.length)continue;const r=both(D,ll,at);o.bg.push({d:-sign*d,p:r.p,v:r.v})}}
// alarm: event score above every ordinary day in the same window
const alarm=(o,det,j)=>o[det][j]&&o[det][j][0]>Math.max(...o.bg.map(x=>x[det][j]?x[det][j][0]:-99));
// earthquakes: USGS catalogue, M5.3-7.5, 50-1,500 km from the fjord, 2017 to Nov 2025, first of each month, first 25 with all stations;
// both() is run with the quake's own epicentre as `at`, against the fjord's ordinary-day limits
// shaking: 25-60 s vertical power in the 600 s after t + distance/5 km/s, dB over the median 600 s block before; median over stations

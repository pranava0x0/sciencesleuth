// Match USGS wind turbines to NOAA daily temperature stations. Run in a browser console on
// https://energy.usgs.gov/api/uswtdb/v1/turbines?select=case_id&limit=1 (the turbine database's own site),
// because the build machine cannot reach that host. Output: one line per station with five or more turbines
// of 500 kW or larger within 5 km: id, first and last year of daily minimum temperature, then for each
// project year: year, turbines within 2 km, turbines within 5 km, nearest turbine in km.
// Saved by hand as data/evidence/wind-farm-stations/turbine-matches.csv (22 Dec 2026, 77,839 turbines).
let all = [];
for (let off = 0; ; off += 20000) {
  const r = await fetch(`/api/uswtdb/v1/turbines?select=p_year,t_cap,xlong,ylat&order=case_id&limit=20000&offset=${off}`);
  const j = await r.json();
  all = all.concat(j);
  if (j.length < 20000) break;
}
const inv = await (await fetch('https://noaa-ghcn-pds.s3.amazonaws.com/ghcnd-inventory.txt')).text();
const st = [];
for (const l of inv.split('\n')) {
  if (/^US[CWR]/.test(l) && l.slice(31, 35) == 'TMIN') {
    const f = +l.slice(36, 40), e = +l.slice(41, 45);
    if (f <= 2010 && e >= 2015 && !/^USC005[01]/.test(l) && !/^USR0000H/.test(l))
      st.push({ id: l.slice(0, 11), la: +l.slice(12, 20), lo: +l.slice(21, 30), f, e });
  }
}
const grid = {};
for (const t of all) {
  if (t.ylat == null) continue;
  const k = Math.floor(t.ylat * 10) + '_' + Math.floor(t.xlong * 10);
  (grid[k] = grid[k] || []).push(t);
}
const P = Math.PI / 180, res = [];
for (const s of st) {
  const by = {};
  let tot = 0;
  const gi = Math.floor(s.la * 10), gj = Math.floor(s.lo * 10);
  for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (const t of (grid[(gi + a) + '_' + (gj + b)] || [])) {
    const x = (t.xlong - s.lo) * P * Math.cos((t.ylat + s.la) * P / 2) * 6371, y = (t.ylat - s.la) * P * 6371;
    const d = Math.hypot(x, y);
    if (d <= 5 && (t.t_cap || 0) >= 500) {
      tot++;
      const o = by[t.p_year || 0] = by[t.p_year || 0] || { n2: 0, n5: 0, min: 99 };
      o.n5++;
      if (d <= 2) o.n2++;
      o.min = Math.min(o.min, d);
    }
  }
  if (tot >= 5) res.push(s.id + ' ' + s.f + ' ' + s.e + ' ' + Object.entries(by).map(([k, o]) => [k, o.n2, o.n5, o.min.toFixed(1)].join(',')).join(';'));
}
res.join('\n');

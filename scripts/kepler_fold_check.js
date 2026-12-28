// Kepler light-curve check of a Gaia DR4 transit candidate (KIC 3850464, Gaia-TROI-00951).
// Run in a browser console on https://archive.stsci.edu/missions/kepler/lightcurves/0038/003850464/
// (same-origin, so the FITS files can be read). Results are frozen in data/evidence/gaia-dr4-transits/kepler-check.json.
// Method: long-cadence PDCSAP flux, SAP_QUALITY == 0; each quarter divided by a running median over +/-0.75 d;
// box search (width = Gaia duration, 4 bins of duration/4) over periods within 0.01 d of Gaia's period in steps of 5e-5 d;
// an injected box of Gaia's depth at Gaia's period is recovered as a control.
const files = [...document.querySelectorAll('a')].map(a => a.href).filter(h => h.endsWith('_llc.fits'));
function hdr(buf, off) {
  const td = new TextDecoder(); const h = {}; let p = off;
  for (;;) {
    const blk = td.decode(new Uint8Array(buf, p, 2880)); p += 2880; let end = false;
    for (let i = 0; i < 36; i++) {
      const card = blk.slice(i * 80, i * 80 + 80); const k = card.slice(0, 8).trim();
      if (k === 'END') { end = true; break; }
      if (card[8] === '=') { let v = card.slice(10).split('/')[0].trim(); if (v.startsWith("'")) v = card.slice(10).match(/'([^']*)'/)[1].trim(); else v = Number(v); h[k] = v; }
    }
    if (end) break;
  }
  return [h, p];
}
const sizes = { L: 1, B: 1, I: 2, J: 4, K: 8, E: 4, D: 8, A: 1 };
const lc = [], meta = [];
for (const f of files) {
  const buf = await fetch(f).then(r => r.arrayBuffer()); const [h0, p] = hdr(buf, 0); const [h1, d] = hdr(buf, p);
  const n = h1.NAXIS2, w = h1.NAXIS1; let off = 0; const col = {};
  for (let i = 1; i <= h1.TFIELDS; i++) { const m = h1['TFORM' + i].match(/(\d*)([A-Z])/); const rep = m[1] ? +m[1] : 1; col[h1['TTYPE' + i]] = off; off += rep * sizes[m[2]]; }
  const dv = new DataView(buf, d); let good = 0;
  for (let r = 0; r < n; r++) { const b = r * w; const t = dv.getFloat64(b + col.TIME), fl = dv.getFloat32(b + col.PDCSAP_FLUX), q = dv.getInt32(b + col.SAP_QUALITY);
    if (isFinite(t) && isFinite(fl) && q === 0) { lc.push([t, fl, h0.QUARTER]); good++; } }
  meta.push([h0.QUARTER, n, good]);
}
const byQ = {}; for (const r of lc) (byQ[r[2]] = byQ[r[2]] || []).push(r);
const det = [];
for (const q in byQ) { const a = byQ[q].sort((x, y) => x[0] - y[0]); let j0 = 0, j1 = 0;
  for (let i = 0; i < a.length; i++) { const t = a[i][0]; while (a[j0][0] < t - 0.75) j0++; while (j1 < a.length && a[j1][0] <= t + 0.75) j1++;
    const win = a.slice(j0, j1).map(r => r[1]).sort((x, y) => x - y); det.push([t, a[i][1] / win[win.length >> 1] - 1]); } }
const f = det.map(r => r[1]).sort((a, b) => a - b); const med = f[f.length >> 1];
const mad = f.map(x => Math.abs(x - med)).sort((a, b) => a - b)[f.length >> 1] * 1.4826;
function scan(data, P0, half, step, dur) { let best = null;
  for (let P = P0 - half; P <= P0 + half + 1e-12; P += step) { const nb = Math.round(P / (dur / 4)); const s = new Float64Array(nb), c = new Float64Array(nb);
    for (const [t, x] of data) { const k = Math.floor((((t % P) + P) % P) / P * nb); s[k] += x; c[k]++; }
    let bp = { P, depth: -1e9 }; for (let k = 0; k < nb; k++) { let ss = 0, cc = 0; for (let m = 0; m < 4; m++) { const kk = (k + m) % nb; ss += s[kk]; cc += c[kk]; } const dd = -ss / cc; if (cc > 20 && dd > bp.depth) bp = { P, depth: dd, n: cc }; }
    if (!best || bp.depth > best.depth) best = bp; }
  return best; }
const P = 2.2241003514078552, dur = 0.106516235, depth = 1 - Math.pow(10, -0.4 * 7.536895 / 1000);
const t0 = 2716.0140204705554 + 2455197.5 - 2454833;   // assumes Gaia times are BJD - 2455197.5; the scan itself does not use t0
const real = scan(det, P, 0.01, 5e-5, dur);
const inj = det.map(([t, x]) => { const ph = (((t - t0) % P) + P) % P; return [t, x - ((ph < dur / 2 || ph > P - dur / 2) ? depth : 0)]; });
const injr = scan(inj, P, 0.01, 5e-5, dur);
JSON.stringify({ quarters: meta, points: det.length, scatter_ppm: Math.round(mad * 1e6), expected_depth_ppm: Math.round(depth * 1e6),
  deepest_box_ppm: Math.round(real.depth * 1e6), deepest_box_period: +real.P.toFixed(5), injected_recovered_ppm: Math.round(injr.depth * 1e6), injected_recovered_period: +injr.P.toFixed(5) });

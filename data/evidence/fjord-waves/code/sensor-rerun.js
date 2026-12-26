"use strict";
// Checkpoint scorer. Archived downloader and score recipe remain at 4670f2a.
// Keep the original spectral kernels private. All callers go through checkpoint().
if (require.main === module) {
  console.error('Use node ' + require('node:path').join(__dirname,'tracy-pilot.js') +
    ' for the matched comparison. The archived batch recipe is at 4670f2a.');
  process.exitCode = 1;
}
const RING = {}, V = {PRE: 21600};
(function(){
const W=[10,15,20,30,60,120,240,360,720],PRE=21600,GUARD=300,NF=4096,FA=[2.5e-3,60e-3],LMIN=256,MINS=5,U=3.7,CLIP=10,MAXNAN=.2;
const med=a=>{const b=Float64Array.from(a).sort(),n=b.length;return n?(n%2?b[n>>1]:(b[n/2-1]+b[n/2])/2):NaN};
const geo=(a,b,c,d)=>{const r=Math.PI/180,p=a*r,q=c*r,l=(d-b)*r,cs=Math.sin(p)*Math.sin(q)+Math.cos(p)*Math.cos(q)*Math.cos(l);return [6371*Math.acos(Math.max(-1,Math.min(1,cs))),((Math.atan2(Math.sin(l)*Math.cos(q),Math.cos(p)*Math.sin(q)-Math.sin(p)*Math.cos(q)*Math.cos(l))/r)%360+360)%360]};
const f=[],df=1/NF;let k0=-1;for(let k=0;k<=NF/2;k++){const x=k*df;if(x>=FA[0]&&x<=FA[1]){if(k0<0)k0=k;f.push(x)}}const F=f.length;
const inb=f.map(x=>x>=1/200&&x<=1/40),cs=new Float64Array(NF/2),sn=new Float64Array(NF/2);for(let i=0;i<NF/2;i++){cs[i]=Math.cos(2*Math.PI*i/NF);sn[i]=-Math.sin(2*Math.PI*i/NF)}
const rev=new Uint16Array(NF);for(let i=0;i<NF;i++){let r=0;for(let b=0;b<12;b++)if(i>>b&1)r|=1<<(11-b);rev[i]=r}
const A=new Float64Array(NF),B=new Float64Array(NF);
function fft(a,b){for(let i=0;i<NF;i++){const j=rev[i];if(j>i){let t=a[i];a[i]=a[j];a[j]=t;t=b[i];b[i]=b[j];b[j]=t}}
 for(let s=1;s<NF;s<<=1){const st=NF/(2*s);for(let i=0;i<NF;i+=2*s)for(let j=0,k=0;j<s;j++,k+=st){const p=i+j,q=p+s,c=cs[k],d=sn[k],x=a[q]*c-b[q]*d,y=a[q]*d+b[q]*c;a[q]=a[p]-x;b[q]=b[p]-y;a[p]+=x;b[p]+=y}}}
const hann={};const han=L=>hann[L]||(hann[L]=Float64Array.from({length:L},(_,i)=>.5-.5*Math.cos(2*Math.PI*i/(L-1))));
function prep(x,s,L,out){let n=0,sx=0,st=0;for(let i=0;i<L;i++){const v=x[s+i];if(v===v){n++;sx+=v;st+=i}}if((L-n)/L>MAXNAN)return false;const m=sx/n,tm=st/n;let a=0,b=0;for(let i=0;i<L;i++){const v=x[s+i];if(v===v){a+=(v-m)*(i-tm);b+=(i-tm)*(i-tm)}}const sl=a/Math.max(b,1e-12),h=han(L);for(let i=0;i<L;i++){const v=x[s+i];out[i]=v===v?(v-m-sl*(i-tm))*h[i]:0}for(let i=L;i<NF;i++)out[i]=0;return true}
function powers(x,starts,L){const P=[];let i=0;const g=starts.length;const pend=[];// pack two real segments per FFT
 const flush=c=>{fft(A,B);const p=new Float64Array(F),q=new Float64Array(F);for(let j=0;j<F;j++){const k=k0+j,m=(NF-k)%NF,ar=(A[k]+A[m])/2,ai=(B[k]-B[m])/2,br=(B[k]+B[m])/2,bi=(A[m]-A[k])/2;p[j]=ar*ar+ai*ai;q[j]=br*br+bi*bi}P.push(p);if(c>1)P.push(q)};
 let c=0;for(;i<g;i++){if(prep(x,starts[i],L,c?B:A)){c++;if(c==2){flush(2);c=0}}}if(c){B.fill(0);flush(1)}return P}
function clip(x,i0){let r=[];for(let i=Math.max(0,i0-PRE);i<Math.max(1,i0-GUARD);i++)if(x[i]===x[i])r.push(x[i]);if(r.length!==PRE-GUARD)throw Error("incomplete baseline");const m=med(r),s=1.4826*med(r.map(v=>Math.abs(v-m)));if(!(s>0))throw Error("flat baseline");const lo=m-CLIP*s,hi=m+CLIP*s;return Float64Array.from(x,v=>v<lo?lo:v>hi?hi:v)}
function contrast(P,L){const n2=Math.ceil(2/L/df),n6=Math.floor(6/L/df),K=P.length,out=new Float64Array(F).fill(NaN),lp=P.map(p=>Float64Array.from(p,v=>Math.log(Math.max(v,1e-300)))),w=n6-n2;
 for(let i=0;i<F;i++){if(!inb[i])continue;const v=[];const l0=Math.max(0,i-n6),l1=i-n2,h0=i+n2+1,h1=Math.min(F,i+n6+1);for(let k=0;k<K;k++){let s=0,c=0;if(l1-l0>=Math.min(3,w)){s+=med(lp[k].subarray(l0,l1));c++}if(h1-h0>=Math.min(3,w)){s+=med(lp[k].subarray(h0,h1));c++}v.push((lp[k][i]-s/c)*10/Math.LN10)}out[i]=med(v)}return out}
// data: {sta:[Z,N,E] Float64Array}, ll:{sta:[lat,lon]}, fj [lat,lon] -> per window [T,f(mHz)] or null
function core(data,ll,fj,i0){const C={};for(const s in data){const [z,n,e]=data[s].map(x=>clip(x,i0)),a=((geo(ll[s][0],ll[s][1],fj[0],fj[1])[1]+180)%360)*Math.PI/180,c=Math.cos(a),d=Math.sin(a);C[s]=[z,n.map((v,i)=>v*c+e[i]*d),n.map((v,i)=>-v*d+e[i]*c)]}
 const dist={};for(const s in data)dist[s]=geo(fj[0],fj[1],ll[s][0],ll[s][1])[0];const Nc={};
 return W.map(wm=>{const ie=i0+wm*60,nm=Object.keys(data).filter(s=>data[s][0].length>=ie&&wm*60-dist[s]/U>=2*LMIN);if(nm.length<3)return null;const is=i0+Math.ceil(Math.max(...nm.map(s=>dist[s]))/U),post=ie-is,L=Math.min(wm>=240?2048:1024,Math.floor(post/2));if(L<LMIN)return null;const hop=Math.max(1,L>>2),S=[],Q=[];for(let i=is;i<ie-L+1;i+=hop)S.push(i);if(S.length<MINS)return null;for(let i=Math.max(0,i0-PRE);i<i0-GUARD-L+1;i+=Math.max(1,L>>1))Q.push(i);
  const X=[];for(const s of nm){let best=null;C[s].forEach((x,ci)=>{const P=powers(x,S,L);if(P.length/S.length<.5)return;const key=s+ci+'_'+L;let N=Nc[key];if(!N){const pp=powers(x,Q,L);if(pp.length<4)return;N=Float64Array.from(pp[0],(_,j)=>med(pp.map(p=>p[j])));Nc[key]=N}
    const c=contrast(P.map(p=>p.map((v,j)=>v/Math.max(N[j],1e-300))),L);best=best?best.map((v,j)=>v!==v?c[j]:c[j]!==c[j]?v:Math.max(v,c[j])):c});if(best)X.push(best)}
  if(X.length<3)return null;return X})}
const stat=X=>{if(!X||X.length<3)return null;let T=-1e9,J=0;for(let j=0;j<F;j++)if(inb[j]){const m=med(X.map(x=>x[j]));if(m>T){T=m;J=j}}return [T,f[J]*1e3,X.length]};
// SEED 2.4 fixed header fields 8, 12 and 16. Keep fractional seconds
// in integer microseconds until all corrections are applied.
function mseed(buf, t0ms, N) {
  const u = new Uint8Array(buf), v = new DataView(buf), channels = {};
  for (let p=0; p<u.length;) {
    if (p+64 > u.length) throw Error('partial record');
    const loc = String.fromCharCode(u[p+13],u[p+14]).trim();
    const ch = String.fromCharCode(u[p+17]);
    const year = v.getUint16(p+20);
    const le = year<1950 || year>2100;
    const field = offset => v.getUint16(p+offset,le);
    const ns = field(30), off = field(44);
    const rf = v.getInt16(p+32,le), rm = v.getInt16(p+34,le);
    const rate = (rf>0 ? rf : -1/rf)*(rm>0 ? rm : -1/rm);
    if (field(20)<1950 || field(20)>2100 || !field(22) || field(22)>366 ||
        u[p+24]>23 || u[p+25]>59 || u[p+26]>59 || field(28)>9999 || rate!==1)
      throw Error('invalid 1 Hz header');
    const base = Date.UTC(field(20),0,field(22),u[p+24],u[p+25],u[p+26]);
    const correction = (u[p+36] & 2) ? 0 : v.getInt32(p+40,le);
    let micros = (field(28)+correction)*100;
    let length, encoding, littleData;
    // Blockette 1001 can follow 1000. Its signed offset also shifts the start.
    let hops = 0;
    for (let b=field(46); b; b=field(b+2)) {
      if (++hops>32 || b<48 || b+8>off || p+b+8>u.length)
        throw Error('invalid blockettes');
      if (field(b)===1000) {
        length = 2 ** u[p+b+6];
        encoding = u[p+b+4];
        littleData = u[p+b+5]===0;
      } else if (field(b)===1001) {
        micros += v.getInt8(p+b+5);
      }
    }
    const elapsed = (base-t0ms)*1000 + micros;
    if (!length || off<48 || off>=length || p+length>u.length ||
        !Number.isSafeInteger(elapsed) || elapsed%1000000 ||
        ([3,4].includes(encoding) && off+4*ns>length))
      throw Error('invalid or off-grid 1 Hz record');
    if (ns) {
      const y = dec(v,p+off,p+length,ns,encoding,littleData);
      const key = loc+'|'+ch;
      const x = channels[key] ||= new Float64Array(N).fill(NaN);
      const start = elapsed/1000000;
      for (let i=0; i<ns; i++) {
        const j = start+i;
        if (j<0 || j>=N) continue;
        if (Number.isFinite(x[j]) && x[j]!==y[i]) throw Error('conflicting samples');
        x[j] = y[i];
      }
    }
    p += length;
  }
  return channels;
}
function dec(v,a,e,ns,enc,le){const y=new Float64Array(ns);if(enc==3||enc==4){for(let i=0;i<ns;i++)y[i]=enc==3?v.getInt32(a+4*i,le):v.getFloat32(a+4*i,le);return y}if(enc!=10&&enc!=11)throw 'enc'+enc;
 const d=[];let x0=0;const sx=(x,b)=>x<<(32-b)>>(32-b);for(let fr=0;a+fr*64+64<=e&&d.length<ns;fr++){const q=a+fr*64,w0=v.getUint32(q,le);for(let i=1;i<16;i++){const c=w0>>>(30-2*i)&3,w=v.getInt32(q+4*i,le);if(fr==0&&i==1){x0=w;continue}if(fr==0&&i==2)continue;if(!c)continue;if(c==1){for(let k=3;k>=0;k--)d.push(sx(w>>(8*k),8))}else if(enc==10){if(c==2){d.push(w>>16,sx(w,16))}else d.push(w)}else{const h=w>>>30;let n,b;if(c==2){if(h==1){n=1;b=30}else if(h==2){n=2;b=15}else{n=3;b=10}}else{if(h==0){n=5;b=6}else if(h==1){n=6;b=5}else{n=7;b=4}}for(let k=n-1;k>=0;k--)d.push(sx(w>>(b*k),b))}}}
 if(d.length<ns)throw Error("short Steim record");y[0]=x0;for(let i=1;i<ns;i++)y[i]=y[i-1]+d[i];if(y[ns-1]!==v.getInt32(a+8,le))throw Error("Steim end mismatch");return y}
Object.assign(RING,{core,stat,mseed,med});})();
// Statistic: for a window [t0+dmax/3.0+300 s, t0+w], split in halves A,B. Per channel: Hann periodogram of each half,
// contrast = power / median of bins 2/Th..8/Th either side (dB). Channel score(f)=min(cA,cB): tone must sit at the same f in both halves.
// Station = max over Z,N,E. Network = median over stations (>=3). Stat = max over 40-200 s. No pre-event whitening, no clipping.
(function(){
const med=a=>{const b=Float64Array.from(a).sort(),n=b.length;return n?(n%2?b[n>>1]:(b[n/2-1]+b[n/2])/2):NaN};V.med=med;
V.dist=(a,b,c,d)=>{const r=Math.PI/180,p=a*r,q=c*r,l=(d-b)*r;return 6371*Math.acos(Math.max(-1,Math.min(1,Math.sin(p)*Math.sin(q)+Math.cos(p)*Math.cos(q)*Math.cos(l))))};
// Hann periodogram of x[s:e) at freqs fr (Hz). null if >10% missing.
V.pg=(x,s,e,fr)=>{const L=e-s;let n=0,sx=0,st=0;for(let i=0;i<L;i++){const v=x[s+i];if(v===v){n++;sx+=v;st+=i}}if(n<.9*L)return null;const m=sx/n,tm=st/n;let a=0,b=0;for(let i=0;i<L;i++){const v=x[s+i];if(v===v){a+=(v-m)*(i-tm);b+=(i-tm)*(i-tm)}}const sl=a/Math.max(b,1e-12),y=new Float64Array(L);for(let i=0;i<L;i++){const v=x[s+i];y[i]=v===v?(v-m-sl*(i-tm))*(.5-.5*Math.cos(2*Math.PI*(i+.5)/L)):0}
 const P=new Float64Array(fr.length);for(let j=0;j<fr.length;j++){const w=2*Math.PI*fr[j],c=2*Math.cos(w);let s1=0,s2=0;for(let i=0;i<L;i++){const s0=y[i]+c*s1-s2;s2=s1;s1=s0}P[j]=s1*s1+s2*s2-c*s1*s2}return P};
V.contrast=(P,n2,n8)=>{const F=P.length,o=new Float64Array(F).fill(NaN);for(let i=0;i<F;i++){const v=[];for(let j=Math.max(0,i-n8);j<=i-n2;j++)v.push(P[j]);for(let j=i+n2;j<=Math.min(F-1,i+n8);j++)v.push(P[j]);if(v.length>=6)o[i]=10*Math.log10(Math.max(P[i],1e-300)/Math.max(med(v),1e-300))}return o};
// one window; returns {T,f(mHz),n,st:{sta:score at f},loo:[..],M} 
V.win=(D,ds,wm,keep)=>{const names=Object.keys(D);if(names.length<3)return null;const is=V.PRE+Math.ceil(Math.max(...names.map(s=>ds[s]))/3.0)+300,ie=V.PRE+wm*60,Th=Math.floor((ie-is)/2);if(Th<240)return null;
 const df=1/(2*Th),flo=Math.max(2.5e-3,5e-3-8/Th),fhi=Math.min(60e-3,25e-3+8/Th),fr=[];for(let f=flo;f<=fhi;f+=df)fr.push(f);const inb=fr.map(f=>f>=5e-3&&f<=25e-3);
 const M={};for(const s of names){let best=null;for(const x of D[s]){const A=V.pg(x,is,is+Th,fr),B=V.pg(x,is+Th,is+2*Th,fr);if(!A||!B)continue;const a=V.contrast(A,4,16),b=V.contrast(B,4,16),c=a.map((v,i)=>Math.min(v,b[i]));best=best?best.map((v,i)=>Math.max(v,c[i])):c}if(best)M[s]=best}
 const u=Object.keys(M);if(u.length<3)return null;const stat=us=>{let T=-1e9,J=-1;for(let j=0;j<fr.length;j++)if(inb[j]){const m=med(us.map(s=>M[s][j]));if(m>T){T=m;J=j}}return [T,J]};const [T,J]=stat(u);
 const r={T:+T.toFixed(2),f:+(fr[J]*1e3).toFixed(3),n:u.length,st:Object.fromEntries(u.map(s=>[s,+M[s][J].toFixed(1)])),loo:u.length>3?u.map(s=>{const [t,j]=stat(u.filter(q=>q!=s));return [s,+t.toFixed(1),+(1e3*fr[j]).toFixed(2)]}):null};if(keep){r.M=M;r.fr=fr}return r};
})();

const PRE = V.PRE, GUARD = 300, MINUTES = [10, 15, 20, 30];

// One sample per second, index PRE is t0. Supply a fixed ordered list of
// [network.station, lat, lon] and fixed Z,N,E channels per station.
function eligible(x) {
  if (!x || x.length < PRE) return false;
  const history = Array.from(x.slice(0, PRE));
  if (!history.every(Number.isFinite)) return false;
  const base = history.slice(0, PRE - GUARD);
  const center = RING.med(base);
  return RING.med(base.map(v => Math.abs(v - center))) > 0;
}

function checkpoint(plan, traces, target, minute) {
  if (!MINUTES.includes(minute)) throw Error('unknown checkpoint');
  if (new Set(plan.map(s => s[0])).size !== plan.length) throw Error('duplicate station');
  const stations = plan.filter(([id]) => {
    const channels = traces[id];
    return channels?.length === 3 && [0, 1, 2].every(i => eligible(channels[i]));
  }).slice(0, 5);
  const ids = stations.map(s => s[0]);
  const missing = reason => ({minute, ids, p: null, v: null, reason});
  if (ids.length < 3) return missing('insufficient pre-event stations');
  const end = PRE + 60 * minute;
  const data = {}, coords = {}, distances = {};
  for (const [id, lat, lon] of stations) {
    coords[id] = [lat, lon];
    distances[id] = V.dist(...target, lat, lon);
    data[id] = [];
    for (const x of traces[id]) {
      const prefix = Float64Array.from(x.slice(0, end), v => Number.isFinite(v) ? v : NaN);
      if (prefix.length !== end || !prefix.every(Number.isFinite))
        return missing('incomplete checkpoint at ' + id);
      const baseline = prefix.subarray(0, PRE - GUARD);
      const mean = baseline.reduce((a,b) => a+b, 0) / baseline.length;
      data[id].push(prefix.map(v => v - mean));
    }
  }
  const primary = RING.stat(RING.core(data, coords, target, PRE)[MINUTES.indexOf(minute)]);
  const secondary = minute >= 15 && V.win(data, distances, minute);
  const score = (strength, frequency, count) => {
    if (!Number.isFinite(strength) || !(frequency > 0) || count < 3) return null;
    return {db: +strength.toFixed(2), seconds: +(1000/frequency).toFixed(1), count};
  };
  const p = primary && score(...primary);
  const v = secondary ? score(secondary.T, secondary.f, secondary.n) : null;
  return {minute, ids, p, v, reason: p ? null : 'insufficient analysis window'};
}

module.exports = {checkpoint, decode: RING.mseed, PRE, MINUTES};

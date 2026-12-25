"use strict";
globalThis.window=globalThis;
// ring.js - port of ring.py ring-1.0 (T_med only, unknown-period band) + miniSEED reader. Runs in browser or node.
(function(G){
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
function clip(x,i0){let r=[];for(let i=Math.max(0,i0-PRE);i<Math.max(1,i0-GUARD);i++)if(x[i]===x[i])r.push(x[i]);if(r.length<100)r=Array.from(x).filter(v=>v===v);if(!r.length)return x;const m=med(r),s=1.4826*med(r.map(v=>Math.abs(v-m)));if(!(s>0))return x;const lo=m-CLIP*s,hi=m+CLIP*s;return Float64Array.from(x,v=>v<lo?lo:v>hi?hi:v)}
function contrast(P,L){const n2=Math.ceil(2/L/df),n6=Math.floor(6/L/df),K=P.length,out=new Float64Array(F).fill(NaN),lp=P.map(p=>Float64Array.from(p,v=>Math.log(Math.max(v,1e-300)))),w=n6-n2;
 for(let i=0;i<F;i++){if(!inb[i])continue;const v=[];const l0=Math.max(0,i-n6),l1=i-n2,h0=i+n2+1,h1=Math.min(F,i+n6+1);for(let k=0;k<K;k++){let s=0,c=0;if(l1-l0>=Math.min(3,w)){s+=med(lp[k].subarray(l0,l1));c++}if(h1-h0>=Math.min(3,w)){s+=med(lp[k].subarray(h0,h1));c++}v.push((lp[k][i]-s/c)*10/Math.LN10)}out[i]=med(v)}return out}
// data: {sta:[Z,N,E] Float64Array}, ll:{sta:[lat,lon]}, fj [lat,lon] -> per window [T,f(mHz)] or null
function core(data,ll,fj,i0){const C={};for(const s in data){const [z,n,e]=data[s].map(x=>clip(x,i0)),a=((geo(ll[s][0],ll[s][1],fj[0],fj[1])[1]+180)%360)*Math.PI/180,c=Math.cos(a),d=Math.sin(a);C[s]=[z,n.map((v,i)=>v*c+e[i]*d),n.map((v,i)=>-v*d+e[i]*c)]}
 const dist={};for(const s in data)dist[s]=geo(fj[0],fj[1],ll[s][0],ll[s][1])[0];const Nc={};
 return W.map(wm=>{const ie=i0+wm*60,nm=Object.keys(data).filter(s=>data[s][0].length>=ie&&wm*60-dist[s]/U>=2*LMIN);if(nm.length<3)return null;const is=i0+Math.ceil(Math.max(...nm.map(s=>dist[s]))/U),post=ie-is,L=Math.min(wm>=240?2048:1024,Math.floor(post/2));if(L<LMIN)return null;const hop=Math.max(1,L>>2),S=[],Q=[];for(let i=is;i<ie-L+1;i+=hop)S.push(i);if(S.length<MINS)return null;for(let i=Math.max(0,i0-PRE);i<i0-GUARD-L+1;i+=Math.max(1,L>>1))Q.push(i);
  const X=[];for(const s of nm){let best=null;C[s].forEach((x,ci)=>{const P=powers(x,S,L);if(P.length/S.length<.5)return;const key=s+ci+'_'+L;let N=Nc[key];if(!N){N=new Float64Array(F).fill(1);if(Q.length>=4){const pp=powers(x,Q,L);if(pp.length>=4)for(let j=0;j<F;j++)N[j]=med(pp.map(p=>p[j]))}Nc[key]=N}
    const c=contrast(P.map(p=>p.map((v,j)=>v/Math.max(N[j],1e-300))),L);best=best?best.map((v,j)=>v!==v?c[j]:c[j]!==c[j]?v:Math.max(v,c[j])):c});if(best)X.push(best)}
  if(X.length<3)return null;return X})}
const stat=X=>{if(!X||X.length<3)return null;let T=-1e9,J=0;for(let j=0;j<F;j++)if(inb[j]){const m=med(X.map(x=>x[j]));if(m>T){T=m;J=j}}return [T,f[J]*1e3,X.length]};
const scan=(d,l,q,i)=>core(d,l,q,i).map(stat);
function mseed(buf,t0ms,N){const u=new Uint8Array(buf),v=new DataView(buf),o={};let p=0;while(p+64<=u.length){const loc=String.fromCharCode(u[p+13],u[p+14]).trim(),ch=String.fromCharCode(u[p+17]);let be=true;let yr=v.getUint16(p+20);if(yr<1950||yr>2100){be=false;yr=v.getUint16(p+20,true)}const le=!be,g=(x)=>v.getUint16(p+x,le);
 const ms=Date.UTC(yr,0,1)+(g(22)-1)*864e5+u[p+24]*36e5+u[p+25]*6e4+u[p+26]*1e3+g(28)/10,ns=g(30),rf=v.getInt16(p+32,le),rm=v.getInt16(p+34,le),off=g(44);let rl=512,enc=11,wb=true,b=g(46);while(b&&b<rl){if(v.getUint16(p+b,le)==1000){enc=u[p+b+4];wb=u[p+b+5]==1;rl=1<<u[p+b+6];break}b=v.getUint16(p+b+2,le)}
 const sr=(rf>0?rf:-1/rf)*(rm>0?rm:-1/rm);
 if(ns>0&&Math.abs(sr-1)<.01){const y=dec(v,p+off,p+rl,ns,enc,!wb),i0=Math.round((ms-t0ms)/1e3),k=loc+'|'+ch,a=o[k]||(o[k]=new Float64Array(N).fill(NaN));for(let i=0;i<ns;i++){const j=i0+i;if(j>=0&&j<N)a[j]=y[i]}}p+=rl}return o}
function dec(v,a,e,ns,enc,le){const y=new Float64Array(ns);if(enc==3||enc==4){for(let i=0;i<ns;i++)y[i]=enc==3?v.getInt32(a+4*i,le):v.getFloat32(a+4*i,le);return y}if(enc!=10&&enc!=11)throw 'enc'+enc;
 const d=[];let x0=0;const sx=(x,b)=>x<<(32-b)>>(32-b);for(let fr=0;a+fr*64+64<=e&&d.length<ns;fr++){const q=a+fr*64,w0=v.getUint32(q,le);for(let i=1;i<16;i++){const c=w0>>>(30-2*i)&3,w=v.getInt32(q+4*i,le);if(fr==0&&i==1){x0=w;continue}if(fr==0&&i==2)continue;if(!c)continue;if(c==1){for(let k=3;k>=0;k--)d.push(sx(w>>(8*k),8))}else if(enc==10){if(c==2){d.push(w>>16,sx(w,16))}else d.push(w)}else{const h=w>>>30;let n,b;if(c==2){if(h==1){n=1;b=30}else if(h==2){n=2;b=15}else{n=3;b=10}}else{if(h==0){n=5;b=6}else if(h==1){n=6;b=5}else{n=7;b=4}}for(let k=n-1;k>=0;k--)d.push(sx(w>>(b*k),b))}}}
 y[0]=x0;for(let i=1;i<ns;i++)y[i]=y[i-1]+d[i];return y}
G.RING={W,scan,core,stat,mseed,geo,med};
})(typeof window!=='undefined'?window:globalThis);

// v.js - independent "split-half line" detector (validation). Runs in own browser tab.
// Statistic: for a window [t0+dmax/3.0+300 s, t0+w], split in halves A,B. Per channel: Hann periodogram of each half,
// contrast = power / median of bins 2/Th..8/Th either side (dB). Channel score(f)=min(cA,cB): tone must sit at the same f in both halves.
// Station = max over Z,N,E. Network = median over stations (>=3). Stat = max over 40-200 s. No pre-event whitening, no clipping.
(function(){
const V=window.V=window.V||{res:{},by:0,err:{},dat:{},q:[],busy:0};
V.WM=[20,30,60,120,240,720];V.PRE=21600;V.NN=V.PRE+43200;
const med=a=>{const b=Float64Array.from(a).sort(),n=b.length;return n?(n%2?b[n>>1]:(b[n/2-1]+b[n/2])/2):NaN};V.med=med;
V.dist=(a,b,c,d)=>{const r=Math.PI/180,p=a*r,q=c*r,l=(d-b)*r;return 6371*Math.acos(Math.max(-1,Math.min(1,Math.sin(p)*Math.sin(q)+Math.cos(p)*Math.cos(q)*Math.cos(l))))};
// miniSEED reader copied from ring.js (checked separately against the ASCII service)
function dec(v,a,e,ns,enc,le){const y=new Float64Array(ns);if(enc==3||enc==4){for(let i=0;i<ns;i++)y[i]=enc==3?v.getInt32(a+4*i,le):v.getFloat32(a+4*i,le);return y}if(enc!=10&&enc!=11)throw 'enc'+enc;
 const d=[];let x0=0;const sx=(x,b)=>x<<(32-b)>>(32-b);for(let fr=0;a+fr*64+64<=e&&d.length<ns;fr++){const q=a+fr*64,w0=v.getUint32(q,le);for(let i=1;i<16;i++){const c=w0>>>(30-2*i)&3,w=v.getInt32(q+4*i,le);if(fr==0&&i==1){x0=w;continue}if(fr==0&&i==2)continue;if(!c)continue;if(c==1){for(let k=3;k>=0;k--)d.push(sx(w>>(8*k),8))}else if(enc==10){if(c==2){d.push(w>>16,sx(w,16))}else d.push(w)}else{const h=w>>>30;let n,b;if(c==2){if(h==1){n=1;b=30}else if(h==2){n=2;b=15}else{n=3;b=10}}else{if(h==0){n=5;b=6}else if(h==1){n=6;b=5}else{n=7;b=4}}for(let k=n-1;k>=0;k--)d.push(sx(w>>(b*k),b))}}}
 y[0]=x0;for(let i=1;i<ns;i++)y[i]=y[i-1]+d[i];return y}
V.mseed=function(buf,t0ms,N){const u=new Uint8Array(buf),v=new DataView(buf),o={};let p=0;while(p+64<=u.length){const loc=String.fromCharCode(u[p+13],u[p+14]).trim(),ch=String.fromCharCode(u[p+17]);let be=true;let yr=v.getUint16(p+20);if(yr<1950||yr>2100){be=false;yr=v.getUint16(p+20,true)}const le=!be,g=(x)=>v.getUint16(p+x,le);
 const ms=Date.UTC(yr,0,1)+(g(22)-1)*864e5+u[p+24]*36e5+u[p+25]*6e4+u[p+26]*1e3+g(28)/10,ns=g(30),rf=v.getInt16(p+32,le),rm=v.getInt16(p+34,le),off=g(44);let rl=512,enc=11,wb=true,b=g(46);while(b&&b<rl){if(v.getUint16(p+b,le)==1000){enc=u[p+b+4];wb=u[p+b+5]==1;rl=1<<u[p+b+6];break}b=v.getUint16(p+b+2,le)}
 const sr=(rf>0?rf:-1/rf)*(rm>0?rm:-1/rm);
 if(ns>0&&Math.abs(sr-1)<.01){const y=dec(v,p+off,p+rl,ns,enc,!wb),i0=Math.round((ms-t0ms)/1e3),k=loc+'|'+ch,a=o[k]||(o[k]=new Float64Array(N).fill(NaN));for(let i=0;i<ns;i++){const j=i0+i;if(j>=0&&j<N)a[j]=y[i]}}p+=rl}return o};
const iso=t=>new Date(t).toISOString().slice(0,19);
V.load=async(S,t0)=>{const a=t0-V.PRE*1e3,D={};await Promise.all(S.map(async s=>{const [n,c]=s[0].split('.');for(let k=0;k<3;k++){try{const r=await fetch(`/fdsnws/dataselect/1/query?net=${n}&sta=${c}&cha=LH?&starttime=${iso(a)}&endtime=${iso(a+V.NN*1e3-1e3)}`);if(r.status==204||r.status==404)return;if(r.status!=200)throw r.status;const b=await r.arrayBuffer();V.by+=b.byteLength;const o=V.mseed(b,a,V.NN);const locs=[...new Set(Object.keys(o).map(k=>k.split('|')[0]))].sort();for(const l of locs){const z=o[l+'|Z'],h=o[l+'|N']||o[l+'|1'],e=o[l+'|E']||o[l+'|2'];if(z&&h&&e){D[s[0]]=[z,h,e];return}}return}catch(x){V.err[x]=(V.err[x]||0)+1;await new Promise(r=>setTimeout(r,1500*(k+1)))}}}));return D};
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
V.job=async j=>{const D=await V.load(V.NS[j.set],j.t);const ds={};for(const s of V.NS[j.set])ds[s[0]]=V.dist(j.fj[0],j.fj[1],s[1],s[2]);V.res[j.id]={n:Object.keys(D).length,w:V.WM.map(w=>V.win(D,ds,w,false))};if(j.keep)V.dat[j.id]=D};
V.run=async()=>{if(V.busy)return;V.busy=1;const w=async()=>{while(V.q.length&&!V.stop){const j=V.q.shift();try{await V.job(j)}catch(x){V.err['job'+x]=(V.err['job'+x]||0)+1}}};await Promise.all([w(),w()]);V.busy=0};
})();
// ---------------------------------------------------------------------------
// Rerun of the "same place, ordinary days" sensor test, saving every score.
// Rules: DETECT-RULES.md, follow-up section of 23 December 2026. Nothing tuned here.
// Usage: node sensor-rerun.js OUTDIR [test]
const fs=require('fs'),path=require('path');
const OUT=process.argv[2]||'out';fs.mkdirSync(OUT,{recursive:true});
const B='https://service.iris.edu',PRE=21600,POST=14400,N=PRE+POST,DAY=864e5,T=x=>Date.parse(x+'Z');
const WAVES=['2015-10-18T05:19:00','2016-02-12T04:10:00','2016-12-30T18:27:00','2017-01-20T08:10:00','2017-06-17T23:39:12','2020-11-28T14:53:00','2023-09-16T12:35:00','2023-10-11T16:50:00','2024-08-07T12:54:00','2024-09-20T00:00:00','2025-08-10T13:26:00'].map(T);
const GL='DK,GE,II,IU,CN',AK='AK,AV,US,IU,II,CN,AT,TA,UW,KP';
const EV=[ // id, kind, time, lat, lon, largest distance km, networks, days after used when days before run out, fixed stations
 ['tracy','wave','2025-08-10T13:26:00',57.85,-133.07,800,AK,0,['AK.R32K','AK.S32K','AK.S31K','AK.U33K','AK.V35K']],
 ['dickson-sep','wave','2023-09-16T12:35:00',72.81,-26.95,1300,GL,0],
 ['dickson-oct','wave','2023-10-11T16:50:00',72.81,-26.95,1300,GL,0],
 ['pedersen','wave','2024-08-07T12:54:00',59.9038,-149.8246,800,AK,0],
 ['karrat','wave','2017-06-17T23:39:12',71.64,-52.344,800,GL,1],
 ['taan','wave','2015-10-18T05:19:00',60.2,-141.1,800,AK,1],
 ['iliamna-2016','no wave','2016-05-22T07:57:00',60.03,-153.09,800,AK,0],
 ['iliamna-2019','no wave','2019-06-21T00:03:00',60.03,-153.09,800,AK,0],
 ['iliamna-2021','no wave','2021-08-05T15:21:00',60.03,-153.09,800,AK,0],
 ['iliamna-2026-08','no wave','2026-08-08T15:57:00',60.03,-153.09,800,AK,0],
 ['iliamna-2026-11','no wave','2026-11-13T13:37:00',60.03,-153.09,800,AK,0],
 ['peters-dome','no wave','2023-09-14T02:06:35',63.1423,-151.1871,800,AK,0],
 ['joffre-1','no wave','2019-05-13T14:40:06',50.341,-122.446,800,AK,0],
 ['joffre-2','no wave','2019-05-16T16:03:12',50.341,-122.446,800,AK,0],
 ['assapaat-0604','no wave','2021-06-13T06:04:00',70.3192,-52.9967,800,GL,0],
 ['assapaat-0704','no wave','2021-06-13T07:04:00',70.3192,-52.9967,800,GL,0],
 ['lamplugh','no wave','2016-06-28T16:20:53',58.77,-136.9,800,AK,1]];
const PW=[10,15,20,30,60,120,240],VW=[15,20,30,60,120,240];
const iso=t=>new Date(t).toISOString().slice(0,19),sleep=ms=>new Promise(r=>setTimeout(r,ms));
let bytes=0;
async function get(u,bin){for(let k=0;k<5;k++){try{const r=await fetch(u);if(r.status===204||r.status===404)return null;if(!r.ok)throw Error('HTTP '+r.status);const b=bin?await r.arrayBuffer():await r.text();bytes+=bin?b.byteLength:b.length;return b}catch(e){if(k===4){console.log('FAILED',String(e),u);throw e}await sleep(2000*(k+1))}}}
// one station, one window: lowest location code with all three parts, mean removed, at least half the samples present
async function one(q,t){const [n,c]=q.split('.'),a=t-PRE*1e3,b=await get(`${B}/fdsnws/dataselect/1/query?net=${n}&sta=${c}&cha=LH?&starttime=${iso(a)}&endtime=${iso(a+N*1e3-1e3)}`,1);if(!b||!b.byteLength)return null;
 const o=RING.mseed(b,a,N);for(const l of [...new Set(Object.keys(o).map(k=>k.split('|')[0]))].sort()){const z=o[l+'|Z'],h=o[l+'|N']||o[l+'|1'],e=o[l+'|E']||o[l+'|2'];if(!z||!h||!e)continue;let ok=0;const D=[z,h,e].map(y=>{let m=0,c=0;for(const v of y)if(v===v){m+=v;c++}m/=c;ok+=c/N;return y.map(v=>v-m)});return ok/3<.5?null:D}return null}
const cache=new Map();
async function load(S,t){const D={},ll={};const R=await Promise.all(S.map(s=>one(s[0],t)));S.forEach((s,i)=>{if(R[i]){D[s[0]]=R[i];ll[s[0]]=[s[1],s[2]]}});return [D,ll]}
const r2=x=>x==null?null:+x.toFixed(2);
function both(D,ll,at){const ds={};for(const s in D)ds[s]=V.dist(at[0],at[1],ll[s][0],ll[s][1]);
 const X=RING.core(D,ll,at,PRE).slice(0,7),p=X.map(x=>RING.stat(x)).map(x=>x&&[r2(x[0]),+(1e3/x[1]).toFixed(1)]);
 const v=VW.map(w=>V.win(D,ds,w)).map(x=>x&&[x.T,+(1e3/x.f).toFixed(1)]);return {p,v}}
// 25-60 s vertical power in the 600 s after t + distance / 5 km per s, against the median earlier 600 s block, in dB; median over stations
function shaking(D,ll,at){const L=600,pw=(x,s)=>{const y=[];for(let i=0;i<L;i++){const v=x[s+i];if(v!==v||v===undefined)return null;y.push(v)}const m=y.reduce((a,b)=>a+b)/L;let P=0;for(let k=10;k<=24;k++){let c=0,d=0;for(let i=0;i<L;i++){const h=(y[i]-m)*(.5-.5*Math.cos(2*Math.PI*(i+.5)/L));c+=h*Math.cos(2*Math.PI*k*i/L);d+=h*Math.sin(2*Math.PI*k*i/L)}P+=c*c+d*d}return P};
 const o=[];for(const s in D){const x=D[s][0],i0=PRE+Math.round(V.dist(at[0],at[1],ll[s][0],ll[s][1])/5),a=pw(x,i0),b=[];for(let i=0;i+L<=PRE-300;i+=L){const q=pw(x,i);if(q)b.push(q)}if(a&&b.length)o.push(10*Math.log10(a/V.med(b)))}return o.length?r2(V.med(o)):null}
async function stations(e){const [id,,ts,la,lo,far,nets,,fix]=e,t=T(ts),d=iso(t).slice(0,10),x=await get(`${B}/fdsnws/station/1/query?net=${nets}&cha=LHZ&latitude=${la}&longitude=${lo}&maxradius=${(far/111.19).toFixed(3)}&minradius=${(50/111.19).toFixed(3)}&starttime=${d}&endtime=${iso(t+DAY).slice(0,10)}&level=station&format=text`);
 let L=(x||'').split('\n').filter(l=>l&&l[0]!=='#').map(l=>{const c=l.split('|');return [c[0]+'.'+c[1],+c[2],+c[3],Math.round(V.dist(la,lo,+c[2],+c[3]))]}).filter((s,i,A)=>s[3]>=50&&s[3]<=far&&A.findIndex(q=>q[0]===s[0])===i).sort((a,b)=>a[3]-b[3]);
 if(fix)L=fix.map(f=>L.find(s=>s[0]===f)||(()=>{throw Error('station not listed '+f)})());const S=[];
 for(const s of L){if(S.length===5)break;if(await one(s[0],t))S.push(s)}return S}
const blocked=t=>WAVES.some(p=>t+144e5>p&&t<p+15*DAY);
async function event(e){const [id,kind,ts,la,lo,,,after]=e,f=path.join(OUT,id+'.json');if(fs.existsSync(f))return JSON.parse(fs.readFileSync(f));
 const t=T(ts),at=[la,lo],S=await stations(e);const o={id,kind,time:ts+'Z',lat:la,lon:lo,stations:S};
 if(S.length<3){o.note='fewer than 3 stations';fs.writeFileSync(f,JSON.stringify(o));return o}
 const [D,ll]=await load(S,t);Object.assign(o,both(D,ll,at));o.shaking_db=shaking(D,ll,at);o.leave_one_out={};
 if(kind==='wave'&&S.length>3)for(const s of S){const q={...D};delete q[s[0]];o.leave_one_out[s[0]]=both(q,ll,at).p}
 o.days=[];const seq=[];for(let d=3;d<=200;d++)seq.push(-d);if(after)for(let d=16;d<=200;d++)seq.push(d);
 for(let i=0;i<seq.length&&o.days.length<60;i+=6){const G=seq.slice(i,i+6).filter(d=>!blocked(t+d*DAY));const R=await Promise.all(G.map(async d=>{const [Q,l]=await load(S,t+d*DAY);return Object.keys(Q).length<S.length?null:{day:d,...both(Q,l,at)}}));for(const r of R)if(r&&o.days.length<60)o.days.push(r)}
 fs.writeFileSync(f,JSON.stringify(o));console.log(iso(Date.now()),id,'stations',S.length,'days',o.days.length,'MB',(bytes/1e6).toFixed(0));return o}
// score above every ordinary day in the same window
const alarm=(o,ev,k,j)=>{const m=Math.max(...o.days.map(x=>x[k][j]?x[k][j][0]:-99));return !!(ev[k][j]&&m>-99&&ev[k][j][0]>m)};
const first=(o,ev,k,W)=>{const j=W.findIndex((w,i)=>alarm(o,ev,k,i));return j<0?null:W[j]};
async function quakes(site,o,slide){const f=path.join(OUT,'quakes-'+site+'.json');if(fs.existsSync(f))return JSON.parse(fs.readFileSync(f));
 const x=await get(`https://earthquake.usgs.gov/fdsnws/event/1/query?format=text&starttime=2017-01-01&endtime=2025-11-30&minmagnitude=5.3&maxmagnitude=7.5&latitude=${o.lat}&longitude=${o.lon}&maxradiuskm=1500&orderby=time-asc`);
 const seen=new Set(),L=[];for(const l of (x||'').split('\n').slice(1)){const c=l.split('|');if(c.length<11)continue;const t=Date.parse(c[1]+'Z'),d=V.dist(o.lat,o.lon,+c[2],+c[3]),m=c[1].slice(0,7);if(d<50||seen.has(m)||blocked(t))continue;seen.add(m);L.push([t,+c[2],+c[3],+c[10],Math.round(d)])}
 const out=[];for(const q of L){if(out.length===25)break;const [D,ll]=await load(o.stations,q[0]);if(Object.keys(D).length<o.stations.length)continue;const at=[q[1],q[2]],b=both(D,ll,at),s=shaking(D,ll,at);out.push({time:iso(q[0])+'Z',lat:q[1],lon:q[2],mag:q[3],km:q[4],shaking_db:s,strong:s!=null&&s>=o.shaking_db-5,first_alarm_p:first(o,b,'p',PW),first_alarm_v:first(o,b,'v',VW),...b})}
 fs.writeFileSync(f,JSON.stringify(out));return out}
(async()=>{if(process.argv[3]==='test')return;const S=[];const R={};
 for(const e of EV){try{const o=await event(e);R[o.id]=o;if(o.days)S.push([o.id,o.kind,o.stations.map(s=>s[0]).join(' '),o.days.length,o.shaking_db,first(o,o,'p',PW),first(o,o,'v',VW)])}catch(x){console.log('ERROR',e[0],String(x));S.push([e[0],e[1],'ERROR '+x])}}
 const Q={};for(const [site,id] of [['tracy','tracy'],['dickson','dickson-sep'],['karrat','karrat'],['pedersen','pedersen']]){try{const q=await quakes(site,R[id]);const s=q.filter(x=>x.strong),n=(A,k)=>A.filter(x=>x[k]!=null&&x[k]<=30).length;Q[site]={all:q.length,strong:s.length,alarms_all:n(q,'first_alarm_p'),alarms_strong:n(s,'first_alarm_p'),second_detector_strong:n(s,'first_alarm_v')};console.log(site,JSON.stringify(Q[site]))}catch(x){console.log('ERROR quakes',site,String(x))}}
 fs.writeFileSync(path.join(OUT,'summary.json'),JSON.stringify({slides:S,quakes:Q,megabytes:Math.round(bytes/1e6)},null,1));console.log(JSON.stringify(S));console.log('DONE')})();

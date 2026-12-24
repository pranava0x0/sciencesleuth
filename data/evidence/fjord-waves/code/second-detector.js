// v.js - independent "split-half line" detector (validation). Runs in own browser tab.
// Statistic: for a window [t0+dmax/3.0+300 s, t0+w], split in halves A,B. Per channel: Hann periodogram of each half,
// contrast = power / median of bins 2/Th..8/Th either side (dB). Channel score(f)=min(cA,cB): tone must sit at the same f in both halves.
// Station = max over Z,N,E. Network = median over stations (>=3). Stat = max over 40-200 s. No pre-event whitening, no clipping.
(function(){
const V=window.V=window.V||{res:{},by:0,err:{},dat:{},q:[],busy:0};
V.WM=[20,30,60,120,240,720];V.PRE=600;V.NN=V.PRE+43200;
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
})();'ok'

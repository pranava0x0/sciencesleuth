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
function scan(data,ll,fj,i0){const C={};for(const s in data){const [z,n,e]=data[s].map(x=>clip(x,i0)),a=((geo(ll[s][0],ll[s][1],fj[0],fj[1])[1]+180)%360)*Math.PI/180,c=Math.cos(a),d=Math.sin(a);C[s]=[z,n.map((v,i)=>v*c+e[i]*d),n.map((v,i)=>-v*d+e[i]*c)]}
 const dist={};for(const s in data)dist[s]=geo(fj[0],fj[1],ll[s][0],ll[s][1])[0];const Nc={};
 return W.map(wm=>{const ie=i0+wm*60,nm=Object.keys(data).filter(s=>data[s][0].length>=ie&&wm*60-dist[s]/U>=2*LMIN);if(nm.length<3)return null;const is=i0+Math.ceil(Math.max(...nm.map(s=>dist[s]))/U),post=ie-is,L=Math.min(wm>=240?2048:1024,Math.floor(post/2));if(L<LMIN)return null;const hop=Math.max(1,L>>2),S=[],Q=[];for(let i=is;i<ie-L+1;i+=hop)S.push(i);if(S.length<MINS)return null;for(let i=Math.max(0,i0-PRE);i<i0-GUARD-L+1;i+=Math.max(1,L>>1))Q.push(i);
  const X=[];for(const s of nm){let best=null;C[s].forEach((x,ci)=>{const P=powers(x,S,L);if(P.length/S.length<.5)return;const key=s+ci+'_'+L;let N=Nc[key];if(!N){N=new Float64Array(F).fill(1);if(Q.length>=4){const pp=powers(x,Q,L);if(pp.length>=4)for(let j=0;j<F;j++)N[j]=med(pp.map(p=>p[j]))}Nc[key]=N}
    const c=contrast(P.map(p=>p.map((v,j)=>v/Math.max(N[j],1e-300))),L);best=best?best.map((v,j)=>v!==v?c[j]:c[j]!==c[j]?v:Math.max(v,c[j])):c});if(best)X.push(best)}
  if(X.length<3)return null;let T=-1e9,J=0;for(let j=0;j<F;j++)if(inb[j]){const m=med(X.map(x=>x[j]));if(m>T){T=m;J=j}}return [T,f[J]*1e3,X.length]})}
function mseed(buf,t0ms,N){const u=new Uint8Array(buf),v=new DataView(buf),o={};let p=0;while(p+64<=u.length){const loc=String.fromCharCode(u[p+13],u[p+14]).trim(),ch=String.fromCharCode(u[p+17]);let be=true;let yr=v.getUint16(p+20);if(yr<1950||yr>2100){be=false;yr=v.getUint16(p+20,true)}const le=!be,g=(x)=>v.getUint16(p+x,le);
 const ms=Date.UTC(yr,0,1)+(g(22)-1)*864e5+u[p+24]*36e5+u[p+25]*6e4+u[p+26]*1e3+g(28)/10,ns=g(30),rf=v.getInt16(p+32,le),rm=v.getInt16(p+34,le),off=g(44);let rl=512,enc=11,wb=true,b=g(46);while(b&&b<rl){if(v.getUint16(p+b,le)==1000){enc=u[p+b+4];wb=u[p+b+5]==1;rl=1<<u[p+b+6];break}b=v.getUint16(p+b+2,le)}
 const sr=(rf>0?rf:-1/rf)*(rm>0?rm:-1/rm);
 if(ns>0&&Math.abs(sr-1)<.01){const y=dec(v,p+off,p+rl,ns,enc,!wb),i0=Math.round((ms-t0ms)/1e3),k=loc+'|'+ch,a=o[k]||(o[k]=new Float64Array(N).fill(NaN));for(let i=0;i<ns;i++){const j=i0+i;if(j>=0&&j<N)a[j]=y[i]}}p+=rl}return o}
function dec(v,a,e,ns,enc,le){const y=new Float64Array(ns);if(enc==3||enc==4){for(let i=0;i<ns;i++)y[i]=enc==3?v.getInt32(a+4*i,le):v.getFloat32(a+4*i,le);return y}if(enc!=10&&enc!=11)throw 'enc'+enc;
 const d=[];let x0=0;const sx=(x,b)=>x<<(32-b)>>(32-b);for(let fr=0;a+fr*64+64<=e&&d.length<ns;fr++){const q=a+fr*64,w0=v.getUint32(q,le);for(let i=1;i<16;i++){const c=w0>>>(30-2*i)&3,w=v.getInt32(q+4*i,le);if(fr==0&&i==1){x0=w;continue}if(fr==0&&i==2)continue;if(!c)continue;if(c==1){for(let k=3;k>=0;k--)d.push(sx(w>>(8*k),8))}else if(enc==10){if(c==2){d.push(w>>16,sx(w,16))}else d.push(w)}else{const h=w>>>30;let n,b;if(c==2){if(h==1){n=1;b=30}else if(h==2){n=2;b=15}else{n=3;b=10}}else{if(h==0){n=5;b=6}else if(h==1){n=6;b=5}else{n=7;b=4}}for(let k=n-1;k>=0;k--)d.push(sx(w>>(b*k),b))}}}
 y[0]=x0;for(let i=1;i<ns;i++)y[i]=y[i-1]+d[i];return y}
G.RING={W,scan,mseed,geo,med};
})(typeof window!=='undefined'?window:globalThis);

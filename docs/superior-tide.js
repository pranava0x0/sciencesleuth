'use strict';
(() => {
  const id = key => document.getElementById(key);
  const data = JSON.parse(id('fold').textContent);
  const svg=id('cycle'), delay=id('delay'), pair=id('pair');
  const presets={carry:0, restart:data.shift, flip:180};
  let angle=0;
  function add(tag,attrs,label=''){
    const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
    node.textContent=label;
    svg.append(node);
    return node;
  }
  function draw(){
    const {days,wave,stats:m,bins}=data.pairs[pair.value];
    const t=angle*Math.PI/180;
    const a=wave[0]*Math.cos(t)-wave[1]*Math.sin(t);
    const b=wave[0]*Math.sin(t)+wave[1]*Math.cos(t);
    const score=100*(2*(a*m.cy+b*m.sy)-a*a*m.cc-2*a*b*m.cs-b*b*m.ss)/m.yy;
    const fitted=bins.map(p=>a*p.c+b*p.s);
    const desc=Math.abs(score).toFixed(2)+'% '+(score>0?'lower':'higher')+' squared error';
    const minutes=Math.round(60*angle/data.speed);
    const clock=Math.floor(minutes/60)+' h '+(minutes%60)+' min';
    for(const [key,value] of Object.entries(presets)){
      id(key).setAttribute('aria-pressed',angle===value);
    }
    delay.setAttribute('aria-valuetext',clock+' delay');
    id('clock').textContent=clock;
    id('result').textContent=desc;
    id('meaning').textContent='Compared with the daily average over '+(days*24).toLocaleString('en-US')+' hours.';
    id('controls').classList.toggle('worse',score<0);
    id('sample').textContent='Each dot averages '+Math.min(...bins.map(p=>p.n))+' to '+Math.max(...bins.map(p=>p.n))+
      ' hourly differences after daily averages were removed. The line uses the same groups of hours.';
    svg.replaceChildren();
    const w=Math.max(250,Math.round(svg.getBoundingClientRect().width));
    const h=w<460?245:300, l=35, r=w-12, top=35, bottom=h-52;
    const x=i=>l+(r-l)*i/24, y=v=>top+(bottom-top)*(.5-v/100);
    svg.setAttribute('viewBox','0 0 '+w+' '+h);
    svg.setAttribute('height',h);
    add('title',{id:'wave-title'},pair.selectedOptions[0].text+' by lunar phase');
    add('desc',{id:'wave-desc'},'Observed averages and model values over one repeating cycle. '+desc+
      ' at '+clock+' delay. The table below lists every point.');
    add('text',{x:l,y:17,class:'axis'},'Difference in millimeters');
    for(const n of [-40,-20,0,20,40]){
      add('line',{x1:l,x2:r,y1:y(n),y2:y(n),class:n?'grid':'zero'});
      add('text',{x:l-6,y:y(n)+4,'text-anchor':'end'},String(n).replace('-','−'));
    }
    for(const hours of [0,3,6,9,12]){
      const xx=x(24*hours*data.speed/360);
      add('text',{x:xx,y:bottom+13,'text-anchor':'middle'},String(hours));
    }
    add('text',{x:(l+r)/2,y:h-10,'text-anchor':'middle',class:'axis'},'Hours into the 12.42-hour cycle');
    const pts=arr=>arr.map((v,i)=>[x(i+.5),y(v)].join(',')).join(' ');
    add('polyline',{points:pts(fitted),class:'prediction'});
    const body=id('values');
    body.replaceChildren();
    bins.forEach((p,i)=>{
      add('circle',{cx:x(i+.5),cy:y(p.y),r:w<460?4:5,class:'measurement'});
      const tr=document.createElement('tr');
      for(const [j,v] of [i+1,p.n,p.y.toFixed(2),fitted[i].toFixed(2)].entries()){
        const cell=document.createElement(j?'td':'th');
        if(!j) cell.scope='row';
        cell.textContent=v;
        tr.append(cell);
      }
      body.append(tr);
    });
  }
  for(const [key,value] of Object.entries(presets)){
    id(key).addEventListener('click',()=>{angle=value;delay.value=value;draw();});
  }
  pair.addEventListener('change',draw);
  delay.addEventListener('input',()=>{angle=Number(delay.value);draw();});
  delay.addEventListener('keydown',e=>{
    if(!['ArrowRight','ArrowUp','ArrowLeft','ArrowDown'].includes(e.key))return;
    e.preventDefault();
    const step=(e.key==='ArrowRight'||e.key==='ArrowUp'?1:-1)*(e.shiftKey?15:1);
    delay.value=Math.round(angle)+step;
    angle=Number(delay.value);
    draw();
  });
  id('experiment').hidden=false;
  draw();
  window.addEventListener('resize',draw);
})();

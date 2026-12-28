'use strict';
(async () => {
  const get = id => document.getElementById(id);
  const station=get('station'), mode=get('baseline'), slider=get('minute');
  const response=await fetch('data/eclipse-edge.json');
  if (!response.ok) throw Error('Missing eclipse receipt');
  const {stations}=await response.json();
  const pct = v => v==null ? '—' : (100*v).toFixed(1)+'%';
  const time = t => Math.floor(t/60)+':'+String(t%60).padStart(2,'0');

  function draw() {
    const {rows,days}=stations[station.value];
    const day=days['14'];
    const i=Number(slider.value);
    const [end,uniform,rim,dx,dy,r]=rows[i];
    const observed=rows.map(([t],j)=>{
      const v=day.ratios?.[j];
      if (v==null) return null;
      const scale=day.early+(day.late-day.early)*(t-895)/265;
      return v*scale/({primary:scale,first:day.early,last:day.late}[mode.value]);
    });
    const moon=get('moon');
    moon.setAttribute('cx',98*dx);
    moon.setAttribute('cy',-98*dy);
    moon.setAttribute('r',98*r);
    get('clock').textContent=time(end)+' UTC';
    slider.setAttribute('aria-valuetext',time(end)+' Universal Time');
    const v=observed[i];
    const entries=[['Uniform',uniform],['Dim rim',rim],['Station',v]];
    get('values').innerHTML=entries.map(([k,z])=>`<div><span>${k}</span><b>${pct(z)}</b></div>`).join('');
    const chart=get('curve');
    const w=chart.clientWidth, h=w<410?207:255;
    const x=j=>42+(w-65)*j/(rows.length-1);
    const top=Math.max(...observed)>1.12 ? 1.4 : 1.15;
    const y=z=>h-28-(h-40)*z/top;
    const label=(u,v,s,a='middle')=>`<text x="${u}" y="${v}" text-anchor="${a}">${s}</text>`;
    const tested=rows.map((r,j)=>r[1]<=.9?j:-1).filter(j=>j>=0);
    let svg=`<rect fill="#1c373d" x="${x(tested[0])}" y="8" width="${x(tested.at(-1))-x(tested[0])}" height="${h-36}"/>`;
    for (const z of [0,.25,.5,.75,1,...(top>1.2?[1.25]:[])]) {
      svg+=label(37,y(z)+4,Math.round(z*100)+'%','end');
      svg+=`<path d="M42 ${y(z)} H${w-23}" stroke="#3c575c"/>`;
    }
    rows.forEach(([t],j)=>{if(t%60===0)svg+=label(x(j),h-5,time(t));});
    for (const col of [1,2]) {
      const points=rows.map((a,j)=>x(j)+','+y(a[col])).join(' ');
      svg+=`<polyline points="${points}" fill="none" stroke="${col===1?'#78d6ec':'#ffc25c'}" stroke-width="2.6" stroke-dasharray="${col===1?'5 4':'none'}"/>`;
    }
    svg+=`<path d="M${x(i)} 8 V${h-28}" stroke="#ffefc5" stroke-width="1.5"/>`;
    observed.forEach((p,j)=>{
      if(p!==null)svg+=`<circle cx="${x(j)}" cy="${y(p)}" r="${j===i?5:2.8}" fill="#fff" stroke="#10242a" stroke-width="1"/>`;
    });
    const info=entries.map(([k,z])=>k+' '+(z===null?'unavailable':pct(z))).join(', ');
    chart.innerHTML=`<svg role="img" aria-label="Daylight during the eclipse. At ${time(end)} UTC, ${info}." viewBox="0 0 ${w} ${h}">${svg}</svg>`;
    const scores=day[mode.value];
    const summary=scores ? `Average miss across ${scores.good} intervals in the shaded window · Uniform ${(100*scores.uniform).toFixed(2)}, dim rim ${(100*scores.rim).toFixed(2)} percentage points.` :
      'Cortez has no usable sunlight readings. Only the two model curves are shown.';
    get('reading').textContent=summary+(v>1?' Above 100% means more light than the estimated baseline.':'');
    get('values').setAttribute('aria-label',info);
  }

  function peak() {
    const rows=stations[station.value].rows;
    slider.value=rows.reduce((a,r,j)=>r[1]<rows[a][1]?j:a,0);
    draw();
  }
  station.addEventListener('change',peak);
  mode.addEventListener('change',draw);
  slider.addEventListener('input',draw);
  get('peak').addEventListener('click',peak);
  get('instrument').hidden=false;
  peak();
  new ResizeObserver(draw).observe(get('curve'));
})().catch(()=>{
  const f=document.getElementById('instrument');
  f.textContent='The interactive eclipse could not load. The station comparison follows below.';
  f.hidden=false;
});

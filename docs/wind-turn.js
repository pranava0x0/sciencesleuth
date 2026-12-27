'use strict';
(async () => {
  const game = document.querySelector('#game');
  const basin = document.querySelector('#basin');
  const select = document.querySelector('#storm');
  const outcome = document.querySelector('#outcome');
  const buttons = [...game.querySelectorAll('.pick')];
  const response = await fetch('data/wind-turn.json');
  if (!response.ok) throw Error('Receipt unavailable');
  const {basins} = await response.json();
  const sum = a => a.reduce((x,y) => x+y,0);
  const balance = p => (p.radii[0]+p.radii[3]-p.radii[1]-p.radii[2])/sum(p.radii);
  const records = () => basins[basin.value].records;
  const current = () => records()[select.selectedIndex];
  // Fixed presentation order depends only on the archive ID.
  function westIndex() {
    return [...current().id].reduce((a,c) => (31*a+c.charCodeAt(0))%997,0)%2;
  }
  function shape(p, index, revealed) {
    const max = Math.max(...current().pair.flatMap(f => f.radii));
    const chart = document.getElementById(index ? 'shape-b' : 'shape-a');
    const size = Math.max(140,Math.min(320,chart.clientWidth));
    const edge = size/2-20;
    const label = (x,y,t) => `<text x="${x}" y="${y+4}" text-anchor="middle">${t}</text>`;
    const names = ['NE','SE','SW','NW'];
    const lengths = p.radii.map((r,i) => names[i]+' '+r);
    const desc = (index?'B':'A')+' wind reach in nautical miles. '+lengths.join(', ');
    let marks = '';
    for (const t of [.5,1]) marks += `<circle r="${edge*t}" fill="none" stroke="#99aaa9" stroke-dasharray="3 3"/>`;
    p.radii.forEach((r,i) => {
      const d = edge*r/max;
      if (r) marks += `<path transform="rotate(${90*i})" d="M0 0 V${-d} A${d} ${d} 0 0 1 ${d} 0 Z" fill="${i===0||i===3?'#167576':'#c16823'}" fill-opacity=".87" stroke="#193a39"/>`;
    });
    marks += `<path d="M${-edge} 0H${edge}M0 ${-edge}V${edge}" stroke="#344948" stroke-width="1"/>
      <circle r="3" fill="white" stroke="#193a39"/>`;
    const offset = edge+10;
    marks += label(0,-offset,'N')+label(offset,0,'E')+label(0,offset,'S')+label(-offset,0,'W');
    const info = revealed ? `<b>${p.east<0?'West':'East'}bound</b>${p.time.slice(0,10)}<br>${p.time.slice(11,16)} UTC<br>Balance ${balance(p).toFixed(2)}` : '';
    chart.innerHTML = `<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="${desc}"><g transform="translate(${size/2} ${size/2})">${marks}</g></svg>
      <div class="stats"><span>NW ${p.radii[3]} · NE ${p.radii[0]}</span><br><span>SW ${p.radii[2]} · SE ${p.radii[1]}</span>${info}</div>`;
  }
  let guess = null;
  function render() {
    const west = westIndex();
    const [a,b] = current().pair;
    buttons.forEach((button,i) => {
      shape(i===west?a:b,i,guess!==null);
      button.setAttribute('aria-pressed', String(guess===i));
    });
    if (guess===null) {
      outcome.textContent = '';
      return;
    }
    const rank = balance(a)>balance(b);
    const flip = balance(a)>0 && balance(b)<0;
    outcome.textContent = (guess===west?'Correct. ':'Try another pair. ')+(west?'B':'A')+
      ' was westbound. The wind rule '+(rank?'got this pair right. ':'missed this pair. ')+
      (flip?'The longer reach was north going west and south going east. ':
            'The pair did not show the expected switch. ')+
      (a.time<b.time?'The earlier snapshot was westbound.':'The earlier snapshot was eastbound.');
  }
  function reset() { guess = null; render(); }
  function populate() {
    select.replaceChildren(...records().map(r => new Option(r.id,r.id)));
    select.selectedIndex = 0;
    reset();
  }
  basin.addEventListener('change',populate);
  select.addEventListener('change',reset);
  buttons.forEach((b,i) => b.addEventListener('click',() => {guess=i;render();}));
  document.getElementById('next').addEventListener('click',() => {
    select.selectedIndex = (select.selectedIndex+1)%records().length;
    reset();
  });
  game.hidden = false;
  populate();
  new ResizeObserver(render).observe(game.querySelector('.twins'));
})().catch(() => {
  const panel = document.getElementById('game');
  panel.textContent = 'The wind diagrams could not load. The comparison follows below.';
  panel.hidden = false;
});

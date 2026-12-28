'use strict';
(async () => {
  const figure = document.getElementById('profiles');
  const selector = document.getElementById('stretch');
  const button = document.getElementById('reveal');
  const response = await fetch('data/fault-width.json');
  if (!response.ok) throw Error('Missing GPS receipt');
  const {sections} = await response.json();
  function draw(name, part, fold, reveal) {
    const panel = document.getElementById(name.toLowerCase());
    const central = fold === 4;
    const held = ([x, index]) => central ? Math.abs(x) <= 10 : fold === index;
    const training = part.cells.filter(c => !held(c));
    const testing = part.cells.filter(held);
    const fit = model => central ? part.exploratory.fits[model] : part.primary.models[model].fits[fold];
    const w = Math.max(265, Math.min(540, panel.clientWidth));
    const X = x => 30 + (w-50)*(x+40)/80;
    const Y = speed => 210 - (speed-10)*4;
    const curve = (model, width) => {
      const [base, scale] = fit(model);
      return Array.from({length:321}, (_,i) => {
        const x = i/4 - 40;
        return (i?'L':'M') + X(x) + ' ' + Y(base + scale*Math.atan(x/width));
      }).join(' ');
    };
    const label = (x,y,s,anchor='middle') => `<text x="${x}" y="${y}" text-anchor="${anchor}">${s}</text>`;
    let svg = label(10,20,'Northwest speed (mm/year)','start');
    if (central) svg += `<rect x="${X(-10)}" y="39" width="${X(10)-X(-10)}" height="177" fill="#e3d9bf"/>`;
    for (const v of [10,20,30,40,50]) {
      svg += `<path d="M30 ${Y(v)} H${w-20}" stroke="#c7cec4"/>` + label(24,Y(v)+5,v,'end');
    }
    svg += `<path d="M${X(0)} 37 V216" stroke="#778477" stroke-dasharray="2 3"/>`;
    for (const x of [-40,-20,0,20,40]) svg += label(X(x),234,x);
    svg += label(12,257,'SW','start') + label(w/2,257,'Distance (km)') + label(w-10,257,'NE','end');
    for (const [x,,v] of training)
      svg += `<circle cx="${X(x)}" cy="${Y(v)}" r="3.7" stroke="#596858" stroke-width="1.4" fill="white"/>`;
    svg += `<g fill="none" stroke-width="2.6"><path d="${curve('narrow',1)}" stroke="var(--sharp)"/>
      <path d="${curve('broad',15)}" stroke="var(--wide)" stroke-dasharray="7 4"/></g>`;
    if (reveal) for (const [x,,v] of testing)
      svg += `<path class="held" d="M${X(x)} ${Y(v)-6} l6 6 -6 6 -6 -6Z" stroke="white" stroke-width="1.2" fill="#222923"/>`;
    const text = reveal
      ? `Average miss on ${testing.length} cells · Narrow ${fit('narrow')[2].toFixed(2)}, broad ${fit('broad')[2].toFixed(2)} mm/year.`
      : `Fit on ${training.length} cells. ${testing.length} hidden. Which curve will miss by less?`;
    panel.querySelector('.drawing').innerHTML = `<svg role="img" aria-label="${name}. Speed drops from southwest to northeast. ${text}" viewBox="0 0 ${w} 270">${svg}</svg>`;
    panel.querySelector('p').textContent = text;
    return name + '. ' + text;
  }
  function render() {
    const fold = Number(selector.value);
    const show = button.dataset.show === 'true';
    button.textContent = show ? 'Hide test points' : 'Reveal test points';
    const descriptions = ['Creeping','Carrizo'].map(k => draw(k, sections[k], fold, show));
    figure.querySelector('.audible').textContent = descriptions.join(' ');
    document.getElementById('explain').textContent = (fold === 4
      ? 'Exploratory test. The shaded strip spans 10 km on either side of the line. Only the outer points set the curves.'
      : 'The circles set the curves. The diamonds test them on a separate stretch along the fault.')
      + ' Each point represents an occupied grid cell. Zero marks the straight reference line. Lower error wins.';
  }
  selector.addEventListener('change',render);
  button.addEventListener('click',() => {
    button.dataset.show = String(button.dataset.show !== 'true');
    render();
  });
  figure.hidden = false;
  render();
  new ResizeObserver(render).observe(figure.querySelector('.plots'));
})().catch(() => {
  const figure = document.getElementById('profiles');
  figure.textContent = 'The interactive charts could not load. Both comparisons follow below.';
  figure.hidden = false;
});

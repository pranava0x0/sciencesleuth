'use strict';
(async () => {
  const board = document.querySelector('#board');
  const rule = document.querySelector('#rule');
  const decade = document.querySelector('#decade');
  const response = await fetch('data/ring-gaps.json');
  if (!response.ok) throw Error('Counts unavailable');
  const {decades} = await response.json();
  for (const d of decades) decade.add(new Option(d.start+'s',d.start));
  decade.value = '1950';
  const sum = numbers => numbers.reduce((a,b) => a+b,0);
  function draw() {
    const row = decades[decade.selectedIndex];
    const test = row.start>=1860;
    const period = decades.filter(d => (d.start>=1860)===test);
    const pick = d => d.tucson.picks[rule.value];
    const hit = d => d.zeros[pick(d)]>=2 && d.zeros.every((z,i)=>i===pick(d)||z<d.zeros[pick(d)]);
    const captured = sum(period.map(d=>d.zeros[pick(d)]));
    const count = sum(period.map(d=>sum(d.zeros)));
    const hits = period.filter(hit).length;
    document.querySelector('#totals').innerHTML =
      `<strong>${test?'1860–1959 test':'1800–1859 comparison'}</strong>
       <span><b>${hits}/${period.length}</b> peaks found</span>
       <span><b>${captured}/${count}</b> missing rings captured</span>`;
    const title = `El Malpais · ${row.start}–${row.start+9} · ${row.n} samples`;
    document.querySelector('#plot-title').textContent = title;
    const bars = document.querySelector('#bars');
    const peak = Math.max(...row.zeros);
    const index = pick(row);
    const year = index + row.start;
    bars.innerHTML = row.zeros.map((z,i)=>{
      const label = String(row.start+i);
      return `<div class="annual${index===i?' mark':''}"><span>${index===i?'◆':''}</span>
        <span>${z}</span><span class="stem" style="height:${z*3.25}px"></span>
        <span class="year"><span class="century">${label.slice(0,2)}</span>${label.slice(2)}</span></div>`;
    }).join('');
    bars.setAttribute('aria-label',title+'. Missing rings by year. '+row.zeros.map((z,i)=>`${row.start+i}, ${z}`).join('. ')+'. Pick '+year+'.');
    const result = peak<2?'No year reached the two-ring minimum.':
      `The highest count was ${peak} in ${row.start+row.zeros.indexOf(peak)}.`;
    document.querySelector('#reading').textContent =
      `${hit(row)?'Hit':'Miss'}. The rule picked ${year}, with ${row.zeros[index]} missing out of ${row.n}. ${result}`+
      (rule.value==='combined' && row.start===1940?' A tie with 1948 went to the earlier year.':'');
  }
  rule.addEventListener('change',draw);
  decade.addEventListener('change',draw);
  document.querySelector('#next').addEventListener('click',()=>{
    decade.selectedIndex=(decade.selectedIndex+1)%decades.length;
    draw();
  });
  board.hidden=false;
  draw();
})().catch(()=>{
  const board=document.querySelector('#board');
  board.hidden=false;
  board.textContent='The chart could not load. The results follow below.';
});

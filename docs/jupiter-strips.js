'use strict';
(() => {
  const el = id => document.getElementById(id);
  const {strips,sky} = JSON.parse(el('ledger').textContent);
  const start = el('start'), mode = el('mode'), strip = el('strip');
  const published = [37,62];
  function day(i,year=false) {
    return new Date(Date.UTC(1609,11,1+i)).toLocaleDateString('en-GB',{
      timeZone:'UTC',day:'numeric',month:'short',year:year?'numeric':undefined
    });
  }
  function compare(s,m) {
    const log = strips[strip.selectedIndex].slice();
    if(strip.selectedIndex===1 && el('extra').checked) log[7]='40';
    return Array.from({length:17},(_,i)=>{
      let observed=log[m>=2?16-i:i];
      if(m%2 && observed!=='-') observed=observed[1]+observed[0];
      const model=sky[s+i];
      const loss=observed==='-'?null:Math.abs(model[0]-observed[0])+Math.abs(model[1]-observed[1]);
      return {observed,model,loss};
    });
  }
  const cost=rows=>rows.reduce((v,r)=>v+(r.loss??0),0);
  function pointCell(pair) {
    const td=document.createElement('td');
    if(pair==='-') {
      td.textContent='—';
      td.setAttribute('aria-label','Skipped');
      return td;
    }
    const marks=document.createElement('span');
    marks.className='marks';
    marks.setAttribute('role','img');
    marks.setAttribute('aria-label',pair[0]+' east, '+pair[1]+' west');
    for(const n of [pair[0],null,pair[1]]) {
      const side=document.createElement('span');
      side.setAttribute('aria-hidden','true');
      if(n!==null) for(let i=0;i<Number(n);i++) side.append(document.createElement('i'));
      else side.className='planet';
      marks.append(side);
    }
    td.append(marks);
    return td;
  }
  let choices;
  function render() {
    const s=Number(start.value), m=mode.selectedIndex;
    const rows=compare(s,m), errors=cost(rows);
    const rank=1+choices.filter(c=>c.errors<errors).length;
    const tied=choices.filter(c=>c.errors===errors).length;
    const exact=rows.filter(r=>r.loss===0).length, n=rows.filter(r=>r.loss!==null).length;
    el('when').textContent=day(s,true);
    start.setAttribute('aria-valuetext',day(s,true));
    el('verdict').textContent=errors+' errors · '+exact+' of '+n+' nights exact · Rank '+rank+' of 364'+
      (tied>1?' ('+tied+' tied)':'');
    el('nightly').replaceChildren(...rows.map(({observed,model,loss},i)=>{
      const tr=document.createElement('tr'),th=document.createElement('th'),td=document.createElement('td');
      th.scope='row';
      th.textContent=day(s+i);
      td.textContent=loss??'—';
      if(loss) td.className='miss';
      tr.append(th,pointCell(observed),pointCell(model),td);
      return tr;
    }));
  }
  function select(s,m) {
    start.value=s;
    mode.selectedIndex=m;
    render();
  }
  function refresh() {
    choices=[];
    for(let s=0;s<=90;s++) for(let m=0;m<4;m++) choices.push({s,m,errors:cost(compare(s,m))});
    choices.sort((a,b)=>a.errors-b.errors);
  }
  function reset() {
    el('doubt').hidden=strip.selectedIndex!==1;
    el('extra').checked=false;
    refresh();
    select(published[strip.selectedIndex],0);
  }
  el('wrong').onclick=()=>{
    const best=choices.find(c=>c.s!==published[strip.selectedIndex]);
    select(best.s,best.m);
  };
  el('right').onclick=()=>select(published[strip.selectedIndex],0);
  el('week').onclick=()=>select(published[strip.selectedIndex]+7,0);
  start.oninput=mode.onchange=render;
  el('extra').onchange=()=>{refresh();render();};
  strip.onchange=reset;
  reset();
  el('desk').hidden=false;
})();

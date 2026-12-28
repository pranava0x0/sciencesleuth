'use strict';
(() => {
  const el = id => document.getElementById(id);
  const data = JSON.parse(el('observations').textContent);
  const buttons = [...document.querySelectorAll('.models button')];
  const day = el('day'), arc = el('arc'), cursor = el('offset');
  for(let i=1;i<=29;i++) day.add(new Option('January '+i,i));
  day.value='15';
  let model=0;
  const signed = n => (n>0?'+':'')+n;
  const median = arr => {
    const a=[...arr].sort((x,y)=>x-y);
    return (a[Math.floor((a.length-1)/2)]+a[Math.floor(a.length/2)])/2;
  };
  const clock = n => String(Math.floor(n/6)%24).padStart(2,'0')+':'+n%6+'0';
  const scores = (records, rule) => {
    const list = Object.values(records).map(traces=>traces[rule]);
    return list[0].map((_,i)=>median(list.map(values=>values[i])));
  };
  const count = (keys,group) => keys.filter(k=>group.includes(k)).length;
  const eligible = keys => keys.length>=8 && count(keys,data.near)>=2 && count(keys,data.far)>=2;

  function draw(){
    buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===model));
    const {days,ticks} = data[arc.value];
    const records = days[Number(day.value)-1];
    const keys = Object.keys(records);
    const ok = eligible(keys);
    const missing = Object.keys(data.names).filter(k=>!records[k]);
    el('omitted').textContent = missing.length?'Incomplete for this search — '+missing.map(k=>data.names[k]).join(', ')+'.':'All records complete.';
    el('coverage').textContent = keys.length+' of 15 complete · '+count(keys,data.near)+' near · '+count(keys,data.far)+' far.';
    el('strips').hidden=!ok;
    el('tracks').replaceChildren();
    el('recorder').querySelector('.note').hidden=!ok;
    if(!ok){
      el('peak').textContent='Too few records to score';
      el('coverage').textContent+=' We need eight, including at least two near and two far.';
      return;
    }
    const med = scores(records,model);
    const best = Math.max(...med);
    const half = (med.length-1)/2;
    const wins = med.flatMap((v,i)=>v===best?[signed((i-half)*10)]:[]);
    const peaks = days.filter(d=>eligible(Object.keys(d))).map(d=>Math.max(...scores(d,model)));
    const rank = 1+peaks.filter(x=>x>best).length;
    const tie = peaks.filter(x=>x===best).length>1;
    el('peak').textContent=(best/20).toFixed(3)+' hPa · '+(tie?'tied for ':'')+'rank '+rank+' of '+peaks.length;
    el('coverage').textContent+=' Peak shift in minutes — '+wins.join(', ')+'.';
    cursor.min=-half*10;
    cursor.max=half*10;
    cursor.value=(med.indexOf(best)-half)*10;

    const readings = keys.map(k=>{
      const row=document.createElement('div');
      row.className='line trace';
      const title=document.createElement('span'), time=document.createElement('small');
      title.append(data.names[k],time);
      const tape=document.createElement('span'), value=document.createElement('span');
      tape.className='band';
      tape.setAttribute('aria-hidden','true');
      const cells=records[k][model].map(v=>{
        const cell=document.createElement('i');
        const color=v>0?'175,58,11':'15,84,145';
        cell.style.backgroundColor='rgba('+color+','+Math.min(1,Math.abs(v)/20)+')';
        tape.append(cell);
        return cell;
      });
      row.append(title,tape,value);
      el('tracks').append(row);
      return {k,time,cells,value};
    });
    function read(){
      const shift=Number(cursor.value), i=half+shift/10;
      el('readout').textContent=signed(shift)+' min';
      cursor.setAttribute('aria-valuetext',signed(shift)+' minutes from model times');
      let positive=0;
      for(const {k,time,cells,value} of readings){
        const v=records[k][model][i];
        if(v>0) positive++;
        const t=ticks[k][model]+shift/10;
        time.textContent=clock(t)+(t>=144?' +1 day':'');
        value.textContent=(v>0?'+':'')+(v/20).toFixed(2);
        cells.forEach((cell,j)=>cell.classList.toggle('picked',j===i));
      }
      el('column').textContent='Median '+(med[i]/20).toFixed(3)+' hPa · '+positive+' of '+keys.length+' positive. Times in UTC.';
    }
    cursor.oninput=read;
    read();
  }
  buttons.forEach((button,i)=>button.addEventListener('click',()=>{model=i;draw();}));
  for(const field of [day,arc]) field.addEventListener('change',draw);
  draw();
  el('recorder').hidden=false;
})();

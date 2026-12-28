// Two boundary columns only. The calendar key is separate from the search.
(() => {
  const samples = {"1984":[{"E":[246,244,262,274,287,301,314,329,342,356,360,371,383,427,438,446,447,433,433,432],"W":[350,354,385,404,414,422,428,432,432,432,432,434,439,451,443,438,437,443,441,435]},{"E":[272,283,297,317,332,347,363,376,397,407,418,430,438,441,451,452,457,457,458,460],"W":[255,267,276,282,295,310,322,336,349,362,378,394,401,429,452,462,442,417,413,418]},{"E":[199,205,213,219,215,215,218,219,225,229,235,241,258,282,289,304,322,338,356,368],"W":[208,209,218,225,232,238,247,255,265,274,287,298,315,338,353,358,375,378,386,389]},{"E":[377,389,412,433,442,433,421,427,437,445,448,443,430,434,426,422,420,415,413,419],"W":[324,335,358,381,408,424,427,417,421,423,412,399,390,396,384,375,382,390,389,391]},{"E":[257,264,278,284,294,301,313,327,339,351,369,385,405,425,449,445,413,399,408,410],"W":[239,246,259,271,281,293,300,316,336,364,385,380,376,392,403,418,435,424,400,418]},{"E":[212,215,229,233,237,244,251,258,267,275,288,299,316,344,361,364,382,395,399,390],"W":[244,246,256,267,276,282,291,303,316,330,350,363,372,390,399,407,436,442,439,440]},{"E":[317,330,351,376,405,426,425,417,423,420,408,397,386,390,380,377,382,381,382,390],"W":[266,279,295,317,332,347,369,383,397,410,418,428,434,445,449,447,449,452,453,456]},{"E":[359,371,397,409,424,428,428,431,429,427,430,438,440,439,434,434,431,436,440,447],"W":[363,380,407,429,440,446,438,429,428,440,443,446,447,441,427,427,427,426,419,416]}],"1990":[{"E":[155,154,163,163,167,174,181,180,185,188,203,212,232,255,263,279,299,327,353,372],"W":[157,160,165,171,179,186,190,195,209,237,248,262,286,324,351,371,394,391,382,389]},{"E":[206,210,229,252,279,305,323,344,369,384,398,406,412,415,418,406,407,411,412,412],"W":[188,203,222,235,245,261,274,279,295,312,330,351,370,398,423,436,442,440,420,383]},{"E":[153,153,157,160,167,177,177,180,181,182,186,198,205,220,229,231,244,260,282,299],"W":[169,177,175,172,177,180,184,178,184,194,202,213,225,242,242,250,265,276,289,313]},{"E":[170,185,194,204,211,219,229,239,252,265,285,303,323,358,383,412,426,435,452,456],"W":[197,209,218,238,259,283,303,326,354,377,391,403,418,438,438,422,413,415,403,396]},{"E":[182,198,214,225,237,252,262,272,284,301,324,341,364,387,419,432,441,437,407,380],"W":[146,157,175,187,189,184,191,196,207,216,219,252,272,300,315,325,343,352,351,348]},{"E":[168,164,163,169,171,173,172,174,181,188,202,206,218,240,240,244,259,272,285,303],"W":[157,158,160,167,176,184,187,187,188,190,199,213,227,247,259,275,302,336,362,384]},{"E":[194,205,225,239,258,281,306,335,359,378,393,406,418,435,433,419,416,406,396,392],"W":[206,208,232,256,279,305,326,344,373,392,399,409,414,428,416,403,405,409,413,412]},{"E":[159,159,170,170,175,183,189,192,206,227,243,257,273,312,340,364,388,391,381,384],"W":[171,185,191,203,212,218,230,242,253,267,281,303,325,362,390,407,424,433,448,449]}]};
  const dates = [15,11,17,13,10,16,12,14];
  const get = id => document.getElementById(id);
  const years = [...document.querySelectorAll('#bench [role="group"] > button')];
  const initial = () => Array.from({length:8},(_,i)=>i);
  const letter = i => 'ABCDEFGH'[i];
  let year = '1984', order = initial(), active = -1;

  // Unscaled integer sums keep ties exact. All links have twenty latitude pairs.
  function matrix(strips) {
    return strips.map(a=>strips.map(b=>a.E.reduce((sum,x,i)=>sum+Math.abs(x-b.W[i]),0)));
  }
  function solve(cost) {
    let best = Infinity, result;
    const path = [];
    function append(mask,sum) {
      if (mask===255) {
        if (sum<best) { best=sum; result=path.slice(); }
        return;
      }
      for (let j=0;j<8;j++) {
        if (mask & (1<<j)) continue;
        const next = sum+(path.length ? cost[path[path.length-1]][j] : 0);
        path.push(j);
        append(mask | (1<<j),next);
        path.pop();
      }
    }
    append(0,0);
    return result;
  }

  function color(v) {
    const ramp = [[61,28,101],[51,85,158],[20,147,158],[115,204,145],[255,231,116]];
    const t = Math.max(0,Math.min(4,(v-150)/75)), k = Math.min(3,Math.floor(t));
    return 'rgb('+ramp[k].map((c,i)=>Math.round(c+(ramp[k+1][i]-c)*(t-k))).join(',')+')';
  }
  function stripe(values) {
    const side = document.createElement('span');
    side.style.background = 'linear-gradient(to bottom,'+[...values].reverse().map((v,i)=>
      color(v)+' '+i*5+'% '+(i+1)*5+'%').join(',')+')';
    return side;
  }
  const buttons=initial().map(pos=>{
    const button=document.createElement('button');
    button.type='button';
    button.addEventListener('click',()=>{
      if (active===-1) active=pos;
      else {
        [order[active],order[pos]]=[order[pos],order[active]];
        active=-1;
      }
      draw();
    });
    get('strips').append(button);
    return button;
  });
  function draw() {
    const strips=samples[year], costs=matrix(strips);
    let total=0;
    years.forEach(b=>b.setAttribute('aria-pressed',b.textContent===year));
    buttons.forEach((button,i)=>{
      const id=order[i], strip=strips[id];
      const link=i ? costs[order[i-1]][id] : 0;
      total+=link;
      const title=letter(id)+(get('dates').checked?' · '+dates[id]:'');
      const block=document.createElement('span');
      block.className='sample';
      block.append(stripe(strip.W),stripe(strip.E));
      const amount=document.createElement('small');
      amount.textContent=i ? (link/20).toFixed(2) : 'Start';
      button.replaceChildren(title,block,amount);
      button.setAttribute('aria-pressed',active===i);
      const day=get('dates').checked?', October '+dates[id]:'';
      const cost=i?', mismatch '+amount.textContent+' Dobson units':', start';
      button.setAttribute('aria-label','Position '+(i+1)+', strip '+letter(id)+day+cost);
    });
    get('total').textContent=(total/20).toFixed(2)+' DU';
    get('feedback').textContent=active>=0 ?
      'Strip '+letter(order[active])+' selected. Choose another to swap or select it again to cancel.' :
      'October '+year+' · '+order.map(letter).join(' → ')+' · '+get('total').textContent+
      (get('dates').checked ? '. Numbers beside letters give the day of October.' : '.');
  }
  function reset() {
    active=-1;
    order=initial();
    get('dates').checked=false;
    draw();
  }
  years.forEach(b=>b.addEventListener('click',()=>{year=b.textContent;reset();}));
  get('solve').addEventListener('click',()=>{
    active=-1;
    order=solve(matrix(samples[year]));
    get('dates').checked=true;
    draw();
  });
  get('reset').addEventListener('click',reset);
  get('dates').addEventListener('change',draw);
  reset();
  get('bench').hidden=false;
})();

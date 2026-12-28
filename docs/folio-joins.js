'use strict';
(() => {
  const id = key => document.getElementById(key);
  const cases = JSON.parse(id('joins').textContent);
  const buttons = [...document.querySelectorAll('#desk button')];
  const pages = {24:'The Tempest · 4',752:'Macbeth · 142',754:'Macbeth · 144',
    755:'Macbeth · 145',779:'Hamlet · 269',780:'Hamlet · 270'};
  const hide = id('hide'), extra = id('extra');
  let source = 779;
  function draw(){
    const x = cases[source], torn = source===779;
    buttons.forEach(b => b.setAttribute('aria-pressed',Number(b.dataset.case)===source));
    id('origin').textContent=pages[source];
    id('word').textContent=x.clue;
    id('variation').textContent=torn?'Give The Tempest 3 the clue “Which” seen in another copy':
      'Try the editors’ “Macb.” in place of “Mcab.” on Macbeth 141';
    const competitor=torn?'The Tempest 3':'Macbeth 141';
    for(const [key,page] of [['a',x.right],['b',x.wrong]]){
      const card=id(key), correct=page===x.right, absent=correct && hide.checked;
      card.classList.toggle('absent',absent);
      card.classList.toggle('mistake',!correct && hide.checked && !extra.checked);
      card.querySelector('.title').textContent=pages[page];
      card.querySelector('p').textContent=absent?'Page withheld':x.openings[page]+' …';
      card.querySelector('small').textContent=absent?'Out of the search':correct?'True next page':'Other opening';
    }
    let verdict='No join', reason='Two openings match “'+x.clue+'” so the rule can’t choose.';
    if(hide.checked && !extra.checked){
      verdict='False join';
      reason='Only '+pages[x.wrong]+' remains. '+(torn?'The torn page has no readable competing clue.':'The competing “'+x.rival+'” has its middle letters reversed.');
    }else if(extra.checked){
      reason='With the trial clue, '+competitor+' also claims '+pages[x.wrong]+'. '+
        (hide.checked?'The rule refuses the only remaining opening.':'The original sender still has two possible openings.');
    }
    id('verdict').textContent=verdict;
    id('reason').textContent=reason;
  }
  buttons.forEach(b=>b.addEventListener('click',()=>{
    source=Number(b.dataset.case);
    hide.checked=extra.checked=false;
    draw();
  }));
  [hide,extra].forEach(control=>control.addEventListener('change',draw));
  draw();
  id('desk').hidden=false;
})();

'use strict';
const input=document.querySelector('#find-contribution');
const rows=[...document.querySelectorAll('.contribution')];
input.addEventListener('input',()=>{const q=input.value.trim().toLocaleLowerCase();let count=0;rows.forEach(row=>{row.hidden=!row.textContent.toLocaleLowerCase().includes(q);if(!row.hidden)count++;});document.querySelector('#contribution-count').textContent=count+' investigations';});

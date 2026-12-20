'use strict';
const escapeHTML=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link=(url,text)=>`<a href="${escapeHTML(url)}" target="_blank" rel="noopener">${escapeHTML(text)}</a>`;
function table(rows){const keys=Object.keys(rows[0]);return `<div class="table-wrap"><table><thead><tr>${keys.map(k=>`<th scope="col">${escapeHTML(k)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${keys.map(k=>`<td>${escapeHTML(r[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;}
function visual(f){
 if(f.visual==='status')return '<div class="status-history"><div><b>Aug 2020</b><span>Retracted</span></div><span aria-hidden="true">→</span><div><b>Sep–Oct 2020</b><span>Reinstated</span></div><span aria-hidden="true">→</span><div class="missing"><b>Crossref today</b><span>Retraction link only</span></div></div>';
 if(f.visual==='chronology')return '<div class="rewind"><strong>1 August</strong><span>← 57 days →</span><strong>5 June</strong></div>';
 return '';
}
fetch('findings.json').then(r=>{if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json();}).then(d=>{
 document.querySelector('#findings').innerHTML=d.findings.map(f=>`<article id="${f.id}"><figure><a href="${escapeHTML(f.image)}" target="_blank" rel="noopener"><img src="${escapeHTML(f.image)}" alt="${escapeHTML(f.alt)}" ${f.id==='amarna'?'':'loading="lazy"'}></a><figcaption>${escapeHTML(f.caption)}</figcaption></figure><div class="story"><h2>${escapeHTML(f.category)}</h2><h3>${escapeHTML(f.title)}</h3><p>${escapeHTML(f.summary)}</p>${visual(f)}${f.caseUrl?`<a class="case-link" href="${escapeHTML(f.caseUrl)}">${escapeHTML(f.caseLabel)}</a>`:""}<details><summary>Evidence & sources</summary><p>${escapeHTML(f.detail)}</p>${table(f.rows)}${f.extraImage?`<a href="${escapeHTML(f.sources[0][1])}"><img class="report" src="${escapeHTML(f.extraImage)}" alt="Complete NASA validation report for K07833.01" loading="lazy"></a>`:''}<ul>${f.sources.map(s=>`<li>${link(s[1],s[0])}</li>`).join('')}</ul></details></div></article>`).join('');
 if(location.hash){const target=document.getElementById(location.hash.slice(1));if(target){const drawer=target.closest("details");if(drawer)drawer.open=true;target.scrollIntoView();}}
}).catch(e=>{document.querySelector('#findings').innerHTML=`<p>Could not load the results (${escapeHTML(e.message)}). <a href="">Retry</a></p>`;});

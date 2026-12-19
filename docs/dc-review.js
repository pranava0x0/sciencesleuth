'use strict';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=x=>Number(x).toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:2});
const office=r=>r.family==='auditor'?'DC Auditor':r.family.startsWith('ethics')?'BEGA':'OIG';
const reportYear=r=>r.scope_note?.includes('FY2025')?'2025':r.date.slice(0,4);
Promise.all(['dc-report-inventory','dc-four-years','dc-review-evidence'].map(x=>fetch(`data/${x}.json`).then(r=>{if(!r.ok)throw Error(x);return r.json()}))).then(([inventory,orders,evidence])=>{
 const unique=new Map();for(const r of inventory.reports){const key=r.sha256||r.url;if(!unique.has(key))unique.set(key,r)}
 const reports=[...unique.values()].sort((a,b)=>b.date.localeCompare(a.date));
 const selected=new Map(evidence.report_priorities.map(r=>[r.raw_file,r]));
 const total=orders.years.reduce((a,r)=>a+r.orders,0);
 $('coverage').textContent=`${total.toLocaleString()} purchase orders. ${reports.length} report files.`;
 $('years').innerHTML=orders.years.map(y=>`<div><strong>${y.year}</strong><span>${y.orders.toLocaleString()} orders</span><span>${reports.filter(r=>reportYear(r)===String(y.year)).length} report files</span></div>`).join('');

 let showAll=false;
 function priorities(){
  const year=$('priority-year').value;
  let list=evidence.report_priorities.filter(r=>!year||r.date.startsWith(year));
  const count=list.length;if(!showAll&&!year)list=list.slice(0,5);
  $('priorities').innerHTML=list.map(r=>`<details class="review-row"><summary>${esc(r.title)}</summary><p class="review-meta">${esc(r.category)} · ${r.date.slice(0,4)} · Previously investigated</p><p>${esc(r.summary)}</p><p>${esc(r.contribution)}</p>${r.rank===1?$('mvs-evidence').innerHTML:''}<p>${esc(r.context)}</p><p>${esc(r.next_check)}</p><p><a href="${esc(r.url)}#page=${r.source_page}">${esc(r.source_title)}, page ${r.source_page}</a>${[...(r.additional_sources||[]),...(r.additional_source?[r.additional_source]:[])].map(a=>`<br><a href="${esc(a.url)}">${esc(a.label)}</a>`).join("")}</p></details>`).join('');
  $('more-priorities').hidden=showAll||!!year||count<=5;
 }
 $('priority-year').addEventListener('change',priorities);$('more-priorities').addEventListener('click',()=>{showAll=true;priorities()});priorities();
 $('order-picks').innerHTML=evidence.order_priorities.map((r,i)=>`<details><summary>${esc(r.vendor)} · ${r.date} · ${money(r.paid_total)} paid</summary><p class="our-check">${esc(r.status)}</p><p>${esc(r.reason)}</p><p>${esc(r.context)}</p><div class="connection"><table><thead><tr><th>Purchase order</th><th>Description</th><th>Ordered</th></tr></thead><tbody>${r.orders.map(o=>`<tr><td>${esc(o.PONUMBER)}</td><td>${esc(o.POTITLE)}</td><td>${money(o.POTOTAL)}</td></tr>`).join('')}</tbody></table></div><p><a href="data/dc-review-evidence.json">Voucher IDs</a> · <a href="https://contracts.ocp.dc.gov/payments/search">Official payment search</a></p></details>`).join('');
 $('all-groups-label').textContent=`All ${orders.groups.length} flagged groups`;
 function groups(){const y=$('group-year').value,reason=$('group-reason').value,q=$('group-search').value.toLowerCase();const rows=orders.groups.filter(g=>(!y||String(g.year)===y)&&(!reason||g.review_group===reason)&&(!q||JSON.stringify(g).toLowerCase().includes(q)));$('group-list').innerHTML=rows.map(g=>`<div class="group"><strong>${esc(g.vendor)}</strong><p>${g.date} · ${esc(g.agency)} · ${g.count} orders · ${money(g.total)}</p><p>${esc(g.reason)}${g.review_group==='Check revision dates'?' · Includes a revised purchase order':''}. ${g.missing_contract_fields} missing contract reference${g.missing_contract_fields===1?'':'s'}.</p><details><summary>Purchase orders and descriptions</summary>${g.orders.map(o=>`<p><b>${esc(o.po)} · ${money(o.amount)}</b><br>${esc(o.title)}<br>Requisition ${esc(o.requisition)} · Contract ${esc(o.contract)}</p>`).join('')}<p>${esc(g.limitation)}</p></details></div>`).join('')||'<p>No matching groups.</p>';}
 ['group-year','group-reason','group-search'].forEach(id=>$(id).addEventListener('input',groups));groups();
 let shown=30;
 function library(){const y=$('report-year').value,o=$('report-office').value,q=$('report-search').value.toLowerCase();const matches=reports.filter(r=>(!y||reportYear(r)===y)&&(!o||office(r)===o)&&(!q||(r.title+' '+r.family).toLowerCase().includes(q)));$('report-count').textContent=`${matches.length} matching reports · showing ${Math.min(shown,matches.length)}`;$('report-rows').innerHTML=matches.slice(0,shown).map(r=>{const pick=selected.get(r.raw_file);const status=pick?'Priority '+pick.rank+' · source checked':r.review;return `<tr><td>${esc(r.date)}</td><td><a class="report-title" href="${esc(r.document_url||r.url)}">${esc(r.title)}</a><span class="source-office">${office(r)}${r.scope_note?' · '+esc(r.scope_note):''}${r.date_note?' · '+esc(r.date_note):''}</span></td><td><span class="status">${esc(status)}</span>${r.pages?`<br><span class="status">${r.pages} pages</span>`:''}</td></tr>`}).join('');$('more-reports').hidden=shown>=matches.length;}
 ['report-year','report-office','report-search'].forEach(id=>$(id).addEventListener('input',()=>{shown=30;library()}));$('more-reports').addEventListener('click',()=>{shown+=30;library()});library();
 const empty=reports.reduce((s,r)=>s+(r.ocr_empty_pages?.length||0),0);
 const pages=reports.reduce((s,r)=>s+(r.pages||0),0),gaps=reports.filter(r=>!r.raw_file||r.review.includes('remain')||r.review.includes('failed'));
 $('method-coverage').innerHTML=`<p>${reports.length} distinct PDF files; ${pages.toLocaleString()} pages. Catalogs checked: OIG audits, inspections, investigations, Medicaid cases, annual publications and recommendation follow-up; all DC Auditor topics; BEGA quarterly and annual publications, plus cited settlements.</p><p>${gaps.length?`${gaps.length} files still have incomplete extraction or access; their individual statuses appear in the index.`:'Every indexed file was downloaded and processed for text. Scanned pages were processed with local OCR; selected findings were checked against their sources.'}${empty?` ${empty} pages produced no OCR text. Rendered checks found blank separators or decorative covers; page numbers are in the manifest.`:''}</p>`;
}).catch(e=>{$('coverage').textContent='The data could not load. Download the report manifest and order data using the links below.';console.error(e)});

const viewTabs = [...document.querySelectorAll('[role="tab"][data-view]')];
function selectView(view, updateHash = false) {
 if (!viewTabs.some(tab => tab.dataset.view === view)) view='new';
 viewTabs.forEach(tab => {
  const active=tab.dataset.view===view;
  tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;
  document.getElementById(tab.getAttribute('aria-controls')).hidden=!active;
 });
 if(updateHash)history.replaceState(null,'',`#${view}`);
}
function viewFromHash(){
 const hash=location.hash.slice(1);
 const view=({reports:'known',purchases:'new',library:'records'})[hash]||hash;
 selectView(view);
 if(hash==='library')$('library').open=true;
 if(hash==='purchases')document.querySelector('.order-review').open=true;
}
viewTabs.forEach((tab,i)=>{
 tab.addEventListener('click',()=>selectView(tab.dataset.view,true));
 tab.addEventListener('keydown',event=>{
  let next;
  if(event.key==='ArrowRight')next=(i+1)%viewTabs.length;
  if(event.key==='ArrowLeft')next=(i+viewTabs.length-1)%viewTabs.length;
  if(event.key==='Home')next=0;
  if(event.key==='End')next=viewTabs.length-1;
  if(next!==undefined){event.preventDefault();viewTabs[next].focus();selectView(viewTabs[next].dataset.view,true)}
 });
});
window.addEventListener('hashchange',viewFromHash);viewFromHash();
fetch('data/dc-card-limits.json').then(r=>r.ok?r.json():null).then(d=>{if(!d?.retrieved)return;const t=new Date(d.retrieved+'T12:00:00Z');$('checked-date').textContent='Data checked '+t.toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'})}).catch(()=>{});

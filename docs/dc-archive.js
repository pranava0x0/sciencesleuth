'use strict';
const el=id=>document.getElementById(id),number=n=>Number(n).toLocaleString('en-US');
let reports=[],page=0;const size=8;
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function link(text,url){const a=node('a',text);a.href=url;return a;}
function render(){
 const q=el('archive-search').value.trim().toLowerCase(),year=el('archive-year').value,office=el('archive-office').value;
 const filtered=reports.filter(r=>(!q||`${r.title} ${r.family} ${r.publisher}`.toLowerCase().includes(q))&&(!office||r.publisher===office)&&(!year||(year==='2022-2025'?r.year>=2022&&r.year<=2025:String(r.year)===year)));
 const pages=Math.max(1,Math.ceil(filtered.length/size));page=Math.min(page,pages-1);
 el('archive-count').textContent=`${number(filtered.length)} matching entries`;
 const root=el('archive-rows');root.replaceChildren();
 for(const r of filtered.slice(page*size,(page+1)*size)){
  const article=node('article',undefined,'archive-record'),date=node('div',`${r.invalid_date?'Date needs checking':r.date||'Undated'} · ${r.publisher==='DC Office of the Inspector General'?'OIG':r.publisher}`,'archive-date'),body=node('div'),title=node('h3');title.append(link(r.title,r.official_url));body.append(title);
  const docs=r.documents||[],status=node('p');
  if(docs.length){status.append(link('Open PDF',docs[0].url));status.append(document.createTextNode(` · ${number(docs[0].pages)} pages`));}
  else status.textContent='PDF not retrieved';
  if(r.document_gaps?.length)status.append(document.createTextNode(' · Attachment gap'));
  body.append(status);
  if(docs.length>1||r.document_gaps?.length){const details=node('details'),summary=node('summary','Documents and gaps'),list=node('ul');details.append(summary);for(const [i,d]of docs.entries()){const li=node('li');li.append(link(`PDF ${i+1} · ${number(d.pages)} pages`,d.url));list.append(li);}for(const gap of r.document_gaps||[]){const li=node('li',typeof gap==='string'?gap:gap.error||gap.status||'Attachment could not be retrieved');list.append(li);}details.append(list);body.append(details);}
  article.append(date,body);root.append(article);
 }
 if(!filtered.length)root.append(node('p','No matching reports. Try a broader term.','archive-empty'));
 el('archive-page').textContent=`${page+1} / ${pages}`;el('archive-prev').disabled=page===0;el('archive-next').disabled=page===pages-1;
}
el('archive-filters').addEventListener('submit',e=>e.preventDefault());
for(const id of ['archive-search','archive-year','archive-office'])el(id).addEventListener(id==='archive-search'?'input':'change',()=>{page=0;render();});
for(const [id,delta]of [['archive-prev',-1],['archive-next',1]])el(id).addEventListener('click',()=>{page+=delta;render();el('archive-count').scrollIntoView({block:'start'});});
fetch('data/dc-history-library.json').then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(data=>{
 reports=data.reports;const c=data.counts;el('archive-coverage').textContent=`${number(c.catalog_entries)} report entries from OIG and DC Auditor. ${number(c.distinct_pdf_sha256)} distinct PDFs retrieved.`;
 for(const y of [...new Set(reports.map(r=>r.year).filter(Boolean))].sort((a,b)=>b-a)){const option=node('option',String(y));option.value=String(y);el('archive-year').append(option);}
 el('archive-method').textContent=`${number(c.catalog_entries_with_downloaded_documents)} entries have downloaded documents; ${number(c.catalog_entries_without_downloaded_documents)} do not. ${number(c.catalog_entries_with_document_gaps)} entries have an attachment gap. The distinct PDFs contain ${number(c.pdf_pages_by_unique_hash)} pages; ${number(c.low_native_text_pages_remaining_by_unique_hash)} still need text extraction in this snapshot.`;
 render();
}).catch(()=>{el('archive-coverage').textContent='The catalog could not load. Download the JSON below or open the source archives.';});

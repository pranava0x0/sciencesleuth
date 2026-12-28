'use strict';
const el=id=>document.getElementById(id),number=n=>Number(n).toLocaleString('en-US');
let reports=[],page=0,screenMap=new Map();const size=typeof matchMedia==='function'&&matchMedia('(max-width:600px)').matches?4:8;
const officeName=p=>p==='DC Office of the Inspector General'?'OIG':p==='DC Board of Ethics and Government Accountability'?'BEGA':p;
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function link(text,url){const a=node('a',text);a.href=url;return a;}
function render(){
 const q=el('archive-search').value.trim().toLowerCase(),year=el('archive-year').value,office=el('archive-office').value,topic=el('archive-topic').value;
 const filtered=reports.filter(r=>(!q||`${r.title} ${r.family} ${r.publisher}`.toLowerCase().includes(q))&&(!topic||(screenMap.get(r.official_url)?.flags||[]).some(f=>f.category===topic))&&(!office||r.publisher===office)&&(!year||(year==='2022-2025'?r.year>=2022&&r.year<=2025:String(r.year)===year)));
 const pages=Math.max(1,Math.ceil(filtered.length/size));page=Math.min(page,pages-1);
 el('archive-count').textContent=`${number(filtered.length)} matching entries`;
 const root=el('archive-rows');root.replaceChildren();
 for(const r of filtered.slice(page*size,(page+1)*size)){
  const article=node('article',undefined,'archive-record'),date=node('div',`${r.invalid_date?'Date needs checking':r.date?'Listed '+r.date:'Undated'} · ${officeName(r.publisher)}`,'archive-date'),body=node('div'),title=node('h3');title.append(link(r.title,r.official_url));body.append(title);
  const docs=r.documents||[],status=node('p');
  if(docs.length){status.append(link(`Open ${(docs[0].format||'pdf').toUpperCase()}`,docs[0].url));if(docs[0].pages)status.append(document.createTextNode(` · ${number(docs[0].pages)} pages`));}
  else status.textContent='PDF not retrieved';
  if(r.document_gaps?.length)status.append(document.createTextNode(' · Attachment gap'));
  body.append(status);
  if(docs.length>1||r.document_gaps?.length||docs.some(d=>d.source_note)){const details=node('details'),summary=node('summary','Documents and gaps'),list=node('ul');details.append(summary);for(const [i,d]of docs.entries()){const li=node('li');li.append(link(`${(d.format||'pdf').toUpperCase()} ${i+1}${d.pages?` · ${number(d.pages)} pages`:''}`,d.url));if(d.source_note)li.append(document.createTextNode(` — ${d.source_note}`));list.append(li);}for(const gap of r.document_gaps||[]){const li=node('li',typeof gap==='string'?gap:gap.error||gap.status||'Attachment could not be retrieved');list.append(li);}details.append(list);body.append(details);}
  const screen=screenMap.get(r.official_url);
  if(screen?.flags?.length){
   const details=node('details'),summary=node('summary','Text matches'),list=node('ul');details.append(summary);
   for(const flag of screen.flags.filter(f=>!topic||f.category===topic)){
    const li=node('li');li.append(document.createTextNode(`${flag.label.replace(/ language$/,'')}: `));
    flag.page_anchors.forEach((p,i)=>{if(i)li.append(document.createTextNode(', '));li.append(link(`p. ${p.pdf_page}${p.text_basis==='ocr'?' (OCR)':''}`,p.url));});list.append(li);
   }details.append(list);body.append(details);
  }
  article.append(date,body);root.append(article);
 }
 if(!filtered.length)root.append(node('p','No matching reports. Try a broader term.','archive-empty'));
 el('archive-page').textContent=`${page+1} / ${pages}`;el('archive-prev').disabled=page===0;el('archive-next').disabled=page===pages-1;
}
el('archive-filters').addEventListener('submit',e=>e.preventDefault());
for(const id of ['archive-search','archive-year','archive-office','archive-topic'])el(id).addEventListener(id==='archive-search'?'input':'change',()=>{page=0;render();});
for(const [id,delta]of [['archive-prev',-1],['archive-next',1]])el(id).addEventListener('click',()=>{page+=delta;render();el('archive-count').scrollIntoView({block:'start'});});
Promise.all(['data/dc-history-library.json','data/dc-bega-history-library.json','data/dc-history-screen-map.json'].map(url=>fetch(url).then(r=>{if(!r.ok)throw Error(r.status);return r.json();}))).then(([data,ethics,screen])=>{
 screenMap=new Map(screen.reports.map(r=>[r.official_url,r]));
 for(const [key,label]of Object.entries(screen.category_labels)){const option=node('option',label.replace(/ language$/,''));option.value=key;el('archive-topic').append(option);}
 el('archive-screen-note').textContent=`${number(screen.counts.catalog_records_with_flags)} entries have topic matches. Open “Text matches” for pages; wording may be a rule, allegation or finding.`;
 reports=[...data.reports,...ethics.reports].sort((a,b)=>(b.date||'').localeCompare(a.date||''));const c=data.counts;el('archive-coverage').textContent=`${number(reports.length)} audit, ethics and advisory entries from OIG, DC Auditor and BEGA. Dates are when each office listed the item, which can differ by days or more from the date on the document.`;
 for(const y of [...new Set(reports.map(r=>r.year).filter(Boolean))].sort((a,b)=>b-a)){const option=node('option',String(y));option.value=String(y);el('archive-year').append(option);}
 const distinct=new Map();for(const r of reports)for(const d of r.documents||[])if(d.pages)distinct.set(d.sha256,d);const pages=[...distinct.values()].reduce((n,d)=>n+d.pages,0),pending=[...distinct.values()].reduce((n,d)=>n+(d.low_native_text_pages_remaining||0),0);
 el('archive-method').textContent=`${number(c.catalog_entries)} OIG/Auditor entries and ${number(ethics.counts.catalog_entries)} BEGA entries. ${number(c.catalog_entries_without_downloaded_documents)} lack downloaded documents; ${number(c.catalog_entries_with_document_gaps)} have an attachment gap. ${number(distinct.size)} distinct PDFs contain ${number(pages)} pages; ${number(pending)} low-text pages remain; scans with printed headers may also need OCR.`;
 render();
}).catch(()=>{el('archive-coverage').textContent='The catalog could not load. Download the JSON below or open the source archives.';});

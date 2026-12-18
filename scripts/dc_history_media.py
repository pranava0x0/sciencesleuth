"""Inventory every PDF attachment returned by DC Auditor WordPress media API.
Useful to resolve broken old report links after migrations; media inventory is distinct
from report inventory because attachments include responses/press releases/appendices.
"""
import concurrent.futures,json,urllib.parse
from dc_history_acquire import RAW,get,write,now
BASE='https://dcauditor.org/wp-json/wp/v2/media?per_page=100&mime_type=application%2Fpdf&page='
def page(n):
 p=get(f'odca-media-{n:03d}.json',BASE+str(n));d=json.loads(p.read_text());assert isinstance(d,list),d;return d
p=get('odca-media-001.json',BASE+'1');h=json.loads(p.with_suffix('.json.source.json').read_text())['headers'];pages=int(next(v for k,v in h.items() if k.lower()=='x-wp-totalpages'));expected=int(next(v for k,v in h.items() if k.lower()=='x-wp-total'))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:parts=list(ex.map(page,range(1,pages+1)))
rows={r['id']:r for part in parts for r in part};write(RAW/'odca-media-inventory.json',{'updated_at':now(),'source_url':BASE+'1','declared_total':expected,'declared_pages':pages,'returned_rows':sum(map(len,parts)),'unique_ids':len(rows),'media':list(rows.values()),'limitation':'WordPress total may include items not exposed in public response; count discrepancy retained. Media attachments are not one-to-one with report records.'});print('Media',len(rows),'unique of declared',expected,'across',pages,'pages',flush=True)

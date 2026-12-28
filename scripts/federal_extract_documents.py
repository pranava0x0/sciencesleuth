"""Extract archived original PDF/DOCX text with page and source identifiers."""
import json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from pypdf import PdfReader
P=Path('data/raw/new/federal/fedconnect');records=[]
for manifest in sorted(P.glob('*-manifest.json')):
    source=json.loads(manifest.read_text())
    for item in source['attachments']:
        path=Path(item['path']);out=path.with_suffix('.pages.json')
        if out.exists():pages=json.loads(out.read_text())
        elif path.suffix=='.pdf':pages=[p.extract_text() for p in PdfReader(path).pages]
        elif zipfile.is_zipfile(path):
            z=zipfile.ZipFile(path)
            if 'word/document.xml' not in z.namelist():continue
            root=ET.fromstring(z.read('word/document.xml'));paras=[]
            for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
                paras.append(''.join(t.text or '' for t in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')))
            pages=['\n'.join(paras)]
        else:continue
        out.write_text(json.dumps(pages,indent=2)+'\n');path.with_suffix('.txt').write_text('\n'.join(pages))
        records.append({'solicitation':source['solicitation'],'source_url':source['url'],'path':str(path),'page_text':str(out),'pages_or_docx_text_blocks':len(pages),'original_name':item.get('disposition'),'sha256':item['sha256']})
(P/'text-index.json').write_text(json.dumps(records,indent=2)+'\n');print(len(records),'original documents',sum(r['pages_or_docx_text_blocks'] for r in records),'PDF pages / DOCX text blocks')

"""Check the two repaired EPA copies. --replay uses private prior copies in memory.

Requires PyMuPDF 1.26.4, pypdf, pdfminer.six and Pillow. Never accepts an
unmasked publisher file for redaction. Never logs document strings.
"""
from collections import Counter
import hashlib
import io
import json
import logging
from pathlib import Path
import re
import sys

import fitz
from pdfminer.high_level import extract_text
from PIL import Image, ImageChops, ImageDraw
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
PAGES = {'epa-tsq-rfq.pdf': [27, 37, 38, 38, 39], 'epa-hq-rfq.pdf': [16, 19, 32, 33]}
CONTACT = re.compile(r'@|mailto:|\b\d{3}[ .-]\d{3}[ .-]\d{4}\b', re.I)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(data):
    """Reject residual text, actions, metadata or incremental saves."""
    with fitz.open(stream=data, filetype='pdf') as doc:
        if (doc.version_count != 1 or doc.embfile_count() or doc.get_xml_metadata() or
                any(v for k,v in doc.metadata.items() if k != 'format')):
            raise ValueError('unexpected metadata or earlier revision')
        for page in doc:
            if (CONTACT.search(page.get_text()) or page.first_annot or page.first_widget or
                    any(link['kind'] != fitz.LINK_GOTO for link in page.get_links())):
                raise ValueError('contact or unexpected active content')
        for i in range(1, doc.xref_length()):
            if re.search(r"@|mailto:",doc.xref_object(i),re.I) or doc.xref_get_key(i,'Type')[1] == '/Metadata':
                raise ValueError('unexpected PDF object')
            if doc.xref_is_stream(i):
                stream = doc.xref_stream(i).replace(b'\0',b'')
                if re.search(rb'mailto:|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',stream,re.I):
                    raise ValueError('contact in decoded stream')
        reader = PdfReader(io.BytesIO(data))
        if (len(reader.pages) != len(doc) or reader.metadata or reader.xmp_metadata or
                any(CONTACT.search(p.extract_text()) for p in reader.pages) or
                CONTACT.search(extract_text(io.BytesIO(data)))):
            raise ValueError('independent extraction failed')


def words(page):
    return Counter(w[4] for w in page.get_text('words') if '@' not in w[4])


def render(page):
    pix = page.get_pixmap(matrix=fitz.Matrix(2,2))
    return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)


def repair(prior, item):
    name = Path(item['copy']).name
    if digest(prior) != item['prior_copy_sha256'] or digest(prior) == item['original_sha256']:
        raise ValueError('expected previously masked copy')
    fitz.TOOLS.set_small_glyph_heights(True)
    with fitz.open(stream=prior, filetype='pdf') as doc:
        boxes = []
        for page in doc:
            for word in page.get_text('words'):
                if '@' in word[4]:
                    rect = fitz.Rect(word[:4])
                    boxes.append((page.number,rect))
                    page.add_redact_annot(rect,fill=(0,0,0),cross_out=False)
            if page.first_annot:
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS,
                                      graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                                      text=fitz.PDF_REDACT_TEXT_REMOVE)
        if [n+1 for n,_ in boxes] != PAGES[name]:
            raise ValueError('unexpected contact locations')
        doc.set_metadata({})
        doc.del_xml_metadata()
        result = doc.tobytes(garbage=4,clean=True,deflate=True,no_new_id=True)
    check(result)
    with fitz.open(stream=prior,filetype='pdf') as old, fitz.open(stream=result,filetype='pdf') as new:
        if len(old) != len(new):
            raise ValueError('page count changed')
        for a,b in zip(old,new):
            if words(a) != words(b) or len(a.get_links()) != len(b.get_links()):
                raise ValueError(f'other text or links changed on page {a.number+1}')
            diff = ImageChops.difference(render(a),render(b))
            for n,rect in boxes:
                if n == a.number:
                    ImageDraw.Draw(diff).rectangle(tuple((rect*2).irect + (-2,-2,2,2)),fill='black')
            if diff.getbbox():
                raise ValueError(f'unexpected rendering change on page {a.number+1}')
    return result, boxes


def records():
    register = json.loads((ROOT/'data/evidence/source-documents/register.json').read_text())
    for name in PAGES:
        item, = [i for i in register['documents'] if i.get('copy') == 'docs/sources/'+name]
        yield item


if __name__ == '__main__':
    logging.disable(logging.WARNING)
    for item in records():
        data = (ROOT/item['copy']).read_bytes()
        if digest(data) != item['copy_sha256']:
            raise ValueError('unreviewed derivative')
        check(data)
        if '--replay' in sys.argv:
            prior = (ROOT/'.private'/('epa-rfq-'+item['prior_copy_sha256']+'.pdf')).read_bytes()
            if repair(prior,item)[0] != data:
                raise ValueError('derivative differs')
        print(item['copy'], 'passed')

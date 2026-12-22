"""Privacy audit reports filenames and counts only, never matched contact values."""
import concurrent.futures,json,subprocess,tempfile,sys
from pathlib import Path
import site_privacy as sp
ROOT=Path(__file__).resolve().parents[1]
def audit():
    hits=[]
    for p in ROOT.rglob('*'):
        if not p.is_file() or '.git' in p.parts or p.suffix not in sp.TYPES or any(x in p.parts for x in ('source-audit','node_modules')):continue
        if p.parts[len(ROOT.parts)] not in ('docs','data'):continue
        text=p.read_text(errors='ignore')
        counts=dict(email=len(sp.EMAIL.findall(text)),phone=len(sp.PHONE.findall(text)))
        if any(counts.values()):hits.append(dict(path=str(p.relative_to(ROOT)),**counts))
    images=[p for p in (ROOT/'docs').rglob('*') if p.suffix.lower() in ('.png','.jpg','.jpeg')]
    def scan(p):
        r=subprocess.run(['tesseract',str(p),'stdout'],text=True,capture_output=True,timeout=90)
        if r.returncode:return dict(path=str(p.relative_to(ROOT)),error='OCR failed')
        counts=dict(email=len(sp.EMAIL.findall(r.stdout)),phone=len(sp.PHONE.findall(r.stdout)))
        return dict(path=str(p.relative_to(ROOT)),**counts) if any(counts.values()) else None
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        imagehits=[x for x in executor.map(scan,images) if x]
    print('PRIVACY_AUDIT '+json.dumps(dict(text_hits=hits,image_hits=imagehits,images_checked=len(images))))
    for p in sorted((ROOT/'docs').rglob('*')):
        if p.is_file() and p.suffix in sp.TYPES:
            old=p.read_text(errors='ignore');new=sp.scrub(old)
            if old!=new:
                p.write_text(new)
                # Only scrubbed text is exported for integration.
                for offset in range(0,len(new),12000):print('SANITIZED_CHUNK '+json.dumps(dict(path=str(p.relative_to(ROOT)),offset=offset,text=new[offset:offset+12000])))
if __name__=='__main__':audit()

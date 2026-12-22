"""Check published contact details without exporting their values or changing files."""
import concurrent.futures, json, subprocess, sys
from pathlib import Path
import site_privacy as sp
ROOT = Path(__file__).resolve().parents[1]

def contact_counts(text, addresses=False):
    counts = dict(email=len(sp.EMAIL.findall(text)), phone=len(sp.PHONE.findall(text)))
    if addresses:
        counts['address'] = sum(sp.address(m) != m[0] for m in sp.ADDRESS.finditer(text))
    return counts

def scan_image(p):
    try:
        result = subprocess.run(['tesseract', str(p), 'stdout'], text=True,
                                capture_output=True, timeout=90)
        if result.returncode:
            return dict(path=str(p), error='OCR failed')
        counts = contact_counts(result.stdout, addresses=True)
        return dict(path=str(p), **counts) if any(counts.values()) else None
    except (OSError, subprocess.TimeoutExpired):
        return dict(path=str(p), error='OCR unavailable or timed out')

def audit(root=ROOT):
    hits, checked = [], sp.reviewed(root)
    for folder in ('docs', 'data'):
        for p in sorted((root / folder).rglob('*')):
            if not p.is_file() or p.suffix.lower() not in sp.TYPES:
                continue
            counts = contact_counts(p.read_text(errors='ignore'), addresses=folder == 'docs')
            if any(counts.values()) and str(p.relative_to(root)) not in checked:
                hits.append(dict(path=str(p.relative_to(root)), **counts))
    images = [p for p in (root / 'docs').rglob('*')
              if p.is_file() and p.suffix.lower() in ('.png', '.jpg', '.jpeg')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        imagehits = [x for x in executor.map(scan_image, images) if x]
    for row in imagehits:
        row['path'] = str(Path(row['path']).relative_to(root))
    binaries = [str(p.relative_to(root)) for folder in ('docs', 'data/evidence')
                for p in (root / folder).rglob('*')
                if p.is_file() and p.suffix.lower() in ('.pdf', '.docx')
                and str(p.relative_to(root)) not in checked]
    print('PRIVACY_AUDIT ' + json.dumps(dict(text_hits=hits, image_hits=imagehits,
          images_checked=len(images), unreviewed_documents=binaries)))
    return 1 if hits or imagehits or binaries else 0

if __name__ == '__main__':
    sys.exit(audit())

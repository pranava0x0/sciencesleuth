"""Verify provided OCR model matches official general English data, unchanged."""
from pathlib import Path
import hashlib,json,urllib.request,datetime
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-blind';p=B/'author-sanitized-src/data/tesseract_model/eng.traineddata';old=B/'author-blind-src/data/tesseract_model/eng.traineddata';v=p.read_bytes();assert v==old.read_bytes(),'Active and sanitized model copies differ'
blob=hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest();url='https://api.github.com/repos/tesseract-ocr/tessdata/contents/eng.traineddata';raw=urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/vnd.github+json'}),timeout=45).read();r=json.loads(raw);(B/'official-eng-model-metadata.json').write_bytes(raw)
out=dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),local_file=str(p.relative_to(B)),local_bytes=len(v),local_sha256=hashlib.sha256(v).hexdigest(),local_git_blob_sha1=blob,official_api=url,official_html=r['html_url'],official_git_blob_api=r['git_url'],official_git_blob_sha1=r['sha'],official_bytes=r['size'],matches_current_official_eng=(blob==r['sha']),active_model_equals_sanitized_copy=True,purpose='Check that provided OCR data is the official general English model, without changing any active run input.')
assert out['matches_current_official_eng'],'Model differs; investigate provenance before calling it standard English data'
(B/'ocr-model-audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))

"""Restrict new controls to clean13patch Coptic photograph before any scores.

The other two candidate source photos have frame/panel contamination under the
color mask. Preserve their audit/freeze but never interpret them as fragments.
"""
from pathlib import Path
import argparse,json,hashlib,datetime,shutil
import shred_lisht_negative_test as base
D=base.D;OLD=base.O;O=D/'negative-controls-v2';O.mkdir(exist_ok=True);original_hashes=base.hashes
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes():return {**original_hashes(),Path(__file__).name:sha(Path(__file__))}
def freeze():
 assert not (O/'prepared.json').exists();p=json.loads((OLD/'prepared.json').read_text());rows=[r for r in p['records'] if r['object_id']==479343];assert len(rows)==13;(O/'inputs').mkdir(exist_ok=True)
 for r in rows:
  for field in ['file','native_file']:shutil.copyfile(OLD/r[field],O/r[field])
 p.update(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_sha256=hashes(),records=rows,restriction='Before scoring any new negative-control geometry/texture, visual audit excluded479290and479249: the dark-gray frame/panel mask sometimes merged unrelated pieces and admitted frame strips. Only479343has13clearly separate source patches, consistent with catalog a–m count; no individual letter mapping assumed. Original bad-pool freeze and masks preserved; no new score was inspected from them.',original_preparation_sha256=sha(OLD/'prepared.json'),original_unused_freeze_sha256=sha(OLD/'freeze.json'))
 (O/'prepared.json').write_text(json.dumps(p,indent=2)+'\n');base.freeze()
base.O=O;base.hashes=hashes
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['freeze','geometry','assess']);args=parser.parse_args();(freeze if args.mode=='freeze' else getattr(base,args.mode))()

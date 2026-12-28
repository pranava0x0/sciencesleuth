"""Build a compact private review index with immutable-file hashes."""
from pathlib import Path
import json,hashlib,datetime
R=Path(__file__).resolve().parents[1];O=R/'rawdata/raw/new/kepler-imaging'
r=json.loads((O/'result.json').read_text());out=dict(target=r['target'],conclusion='Independent PS1 imaging does not exclude an unresolved binary; frozen recovery fails at <=1 arcsec.',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),bands={})
for b,d in r['bands'].items():out['bands'][b]={k:d[k] for k in ['training_count','holdout_count','target_accepted','target_above_threshold','threshold','recovery']};out['bands'][b]['target_fwhm_arcsec']=next(x['gaussian_fwhm_arcsec'] for x in d['accepted'] if x['role']=='target')
paths=list(O.iterdir())+[R/'.private/kepler-imaging-plan.md',R/'.private/kepler-imaging-status.md']+list((R/'scripts').glob('environment_kepler_imaging*.py'))
out['files']=[dict(path=str(p.relative_to(R)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(paths) if p.is_file() and p.name!='review-package.json']
(O/'review-package.json').write_text(json.dumps(out,indent=2)+'\n');print(len(out['files']),'hashed files')

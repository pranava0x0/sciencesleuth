"""Compact review package; no public-page changes."""
from pathlib import Path
import hashlib
import json
from environment_riverdale2024 import ROOT,RAW

def load(name):return json.loads((RAW/name).read_text())
def compact(value):
    if isinstance(value,dict):return {k:compact(v) for k,v in value.items() if k not in ['block_medians','rows']}
    if isinstance(value,list):return [compact(v) for v in value]
    return value

files=[ROOT/'.private/riverdale2024-plan.md',ROOT/'.private/riverdale2024-revised-discharge-sensitivity.md',
       ROOT/'.private/riverdale2024-profile-validation-plan.md',ROOT/'.private/riverdale2024-status.md']
files+=sorted((ROOT/'scripts').glob('environment_riverdale2024*.py'))
files+=sorted(RAW.glob('*.csv'))+sorted(RAW.glob('*.json'))+sorted(RAW.glob('*.png'))
files+=sorted((RAW/'quality-revised-sensitivity').glob('*.json'))
files=[p for p in files if p.name not in ['review-package.json','analysis-artifacts.json']]
manifest=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
(RAW/'analysis-artifacts.json').write_text(json.dumps(dict(files=manifest),indent=2)+'\n')
package=dict(title='Riverdale 2024 station-record episode with failed field-profile corroboration',post_hoc=True,
    conclusion='A larger 2024 diel oxygen swing is reproducible in the fixed-sensor record after broad historical matching. Whole-stream ecological change and its cause remain unconfirmed.',
    primary=compact(load('result.json')),quality_sensitivity=compact(load('quality-revised-sensitivity/result.json')),
    field_profiles=compact(load('horizontal-profile-result.json')),
    field_profile_timing_sensitivities=[compact(load('horizontal-profile-result-timing-shift--1.json')),compact(load('horizontal-profile-result-timing-shift-1.json'))],
    validation=load('validation.json'),profile_validation=load('horizontal-profile-validation.json'),
    source_manifests=['manifest.json','evidence-manifest.json'],artifact_manifest='analysis-artifacts.json',
    figures=['riverdale2024-matched.png','riverdale2024-native-week.png','riverdale2024-horizontal-profiles.png'],
    caveat_for_existing_page='The fixed-sensor record does not establish conditions across the entire stream. Two summer 2024 daytime profiles differed from simultaneous monitor readings, and neither measured the overnight minimum.',
    reproduce=['.venv-kepler/bin/python scripts/environment_riverdale2024_fetch.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_evidence.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_revised.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_validate.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_profiles.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_profiles.py --clock-shift-hours -1',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_profiles.py --clock-shift-hours 1',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_profile_validate.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_plot.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_profile_plot.py',
        '.venv-kepler/bin/python scripts/environment_riverdale2024_package.py'],
    data_reproducibility_note='Downloads are cached and hashes recorded. Future source revisions can change bytes; reproduction of these numbers requires the frozen hashes, especially the reused Riverdale Parquet from the prior analysis.')
(RAW/'review-package.json').write_text(json.dumps(package,indent=2,allow_nan=False)+'\n')
print('Saved review package and',len(manifest),'artifact hashes')

"""Read-only integrity checks for the completed papyrus investigation archive."""
from pathlib import Path
import json,hashlib
import shred_met_join as met
import shred_lisht_two_test as lisht
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';S=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
met.check();lisht.check();print('PASS original Meketre/Lisht source and input hashes')
import shred_lisht_negative_v2 as negative
negative.base.check();print('PASS final additional-control source and input hashes')
N=B/'native/same-pose';f=read(N/'freeze.json')
for name,h in f['source_hashes'].items():assert sha(S/name)==h
for r in f['records']:
 for tr in r['transforms']:
  assert sha(B/tr['native_source'])==tr['native_sha256']
  assert sha(N/tr['output'])==tr['output_sha256']
assert read(N/'assessment.json')['freeze_sha256']==sha(N/'freeze.json')
print('PASS native same-pose source, original, input and freeze links')
for directory,freeze_name,assessment_name in [(N/'upsampled-control','freeze.json','assessment.json'),(B/'lisht-two','native-control-freeze.json','native-controls.json')]:
 f=read(directory/freeze_name)
 for name,h in f['source_sha256'].items():assert sha(S/name)==h
 assert read(directory/assessment_name)['freeze_sha256']==sha(directory/freeze_name)
print('PASS resampling/native-control source and freeze links')
for directory in [B/'lisht-two',B/'lisht-two/negative-controls-v2']:
 assert read(directory/'geometry.json')['freeze_sha256']==sha(directory/'freeze.json')
 assert read(directory/'assessment.json')['geometry_sha256']==sha(directory/'geometry.json')
for name,h in read(B/'join-test/texture-assessment.json')['geometry_hashes'].items():assert sha(B/'join-test'/name)==h
assert read(N/'upsampled-control/freeze.json')['native_assessment_sha256']==sha(N/'assessment.json')
print('PASS saved geometry/assessment chain; no scores recomputed')

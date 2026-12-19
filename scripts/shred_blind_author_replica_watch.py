"""Start the fixed sanitized real3 replica only after its first run finishes.

No parameter is selected from the first score. Separate scorers open answers
only after each corresponding prediction exists. Deadline bounds the launch.
"""
from pathlib import Path
import datetime,time,json,hashlib,subprocess,sys
import shred_blind_author_run as initial
import shred_blind_author_sanitized_run as replica
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-blind';O=B/'author-sanitized-runs';O.mkdir(exist_ok=True)
deadline=datetime.datetime(2026,12,19,5,0,tzinfo=datetime.timezone.utc)
p=O/'watch-prespec.json';assert not p.exists(),'Watcher already prescribed; refusing duplicate'
p.write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),first_prediction=str(B/'author-runs/real3_39/prediction.json'),replica_case='real3_39',launch_deadline_utc=deadline.isoformat(),binary_sha256=hashlib.sha256(replica.BINARY.read_bytes()).hexdigest(),runner_sha256=hashlib.sha256(Path(replica.__file__).read_bytes()).hexdigest(),isolation_audit_sha256=hashlib.sha256((B/'author-sanitized-src/isolation-audit.json').read_bytes()).hexdigest(),parameters='Same fixed README parameters and RNGseed20261218; no response to first-run accuracy.',purpose='Source-sanitization replication; no pristine holdout claim.'),indent=2)+'\n')
while not (B/'author-runs/real3_39/prediction.json').exists():
 if datetime.datetime.now(datetime.timezone.utc)>deadline:raise SystemExit('Launch deadline reached before first prediction; no replica launched')
 time.sleep(30)
print('FIRST_PREDICTION_READY',flush=True);initial.score('real3_39')
assert not (O/'real3_39/run-manifest.json').exists(),'Replica already launched'
replica.run('real3_39');replica.score('real3_39')

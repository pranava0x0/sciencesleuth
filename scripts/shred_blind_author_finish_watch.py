"""Finish already-authorized scoring/reporting without changing any solver run.

The separate real3 replica watcher owns both real3 scores. This controller only
scores completed real1/missing predictions and refreshes own numerical reporting
after the clean replica score exists. Pending computations are never failures.
"""
from pathlib import Path
import datetime,time,json,hashlib,subprocess,sys
import shred_blind_author_run as full
import shred_blind_missing as missing
R=Path(__file__).resolve().parents[1];B=R/'data/raw/new/shred-blind';deadline=datetime.datetime(2026,12,19,7,1,tzinfo=datetime.timezone.utc)
manifest=B/'author-finish-controller.json';assert not manifest.exists(),'Existing finish controller retained; do not launch duplicate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ready_json(p):
 if not p.exists():return False
 try:json.loads(p.read_text());return True
 except json.JSONDecodeError:return False
manifest.write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),deadline_utc=deadline.isoformat(),source_sha256=sha(Path(__file__)),scope='Score only saved real1/missing predictions; real3 watcher owns those scores. Refresh numerical report after clean real3 score exists. No solver binary, parameters, inputs or stage selection changes.',solver_launches=False,report_script_sha256=sha(R/'scripts/shred_blind_author_report.py')),indent=2)+'\n')
last_signature=None
while True:
 for case,scorer in [('real1_27',lambda:full.score('real1_27')),('real1missing_25',missing.score)]:
  d=B/'author-runs'/case
  if ready_json(d/'prediction.json') and not (d/'score.json').exists():scorer()
 paths=[B/'author-runs/real1_27/score.json',B/'author-runs/real1missing_25/score.json',B/'author-runs/real3_39/score.json',B/'author-sanitized-runs/real3_39/score.json'];present=[ready_json(p) for p in paths]
 signature=[sha(p) if ready else None for p,ready in zip(paths,present)]
 if present[-1] and signature!=last_signature:
  result=subprocess.run([str(R/'.venv-kepler/bin/python'),str(R/'scripts/shred_blind_author_report.py')],cwd=R)
  if result.returncode:raise SystemExit('Numerical report failed; preserved scored predictions and source inputs')
  last_signature=signature;print('NUMERICAL_REPORT_UPDATED',datetime.datetime.now(datetime.timezone.utc).isoformat(),flush=True)
 if all(present):print('ALL_AUTHORIZED_SCORES_COMPLETE',flush=True);break
 if datetime.datetime.now(datetime.timezone.utc)>=deadline:
  (B/'author-deadline-status.json').write_text(json.dumps(dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scores_ready={str(p.relative_to(B)):v for p,v in zip(paths,present)},note='Unfinished jobs are not measured algorithm failures. This scoring controller exits without changing running solver processes.'),indent=2)+'\n');print('SCORING_DEADLINE_REACHED',flush=True);break
 time.sleep(30)

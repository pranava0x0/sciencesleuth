"""Post-hoc report of frozen predictions; never imported by a solver.

Exact neighbor accuracy and longest correct contiguous run convey partial utility.
Run only after prediction.json has been saved; raw gt page images are never used.
"""
from pathlib import Path
import json,zipfile,hashlib
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-blind'
records=[]
for method,folder in [('texture baseline',BASE/'runs'),('boundary repair',BASE/'edge-repair/mixed-s8'),('published author port',BASE/'author-runs'),('exploratory shadow CV',BASE/'shadow-cv')]:
 for case in ['real1_27','real2_56','real3_39']:
  if method=='exploratory shadow CV':
   folds=json.loads((folder/'crossvalidation.json').read_text())['folds'];fold=next(f for f in folds if f['test_case']==case);p=folder/f"w{fold['selected_weight']}"/case/'prediction.json'
  else:p=folder/case/'prediction.json'
  if not p.exists():continue
  pred=json.loads(p.read_text());order=pred['predicted_order'];h=hashlib.sha256(p.read_bytes()).hexdigest()
  with zipfile.ZipFile(BASE/'DocDataset.zip') as z:truth=z.read(f'DocDataset/stripes/{case}/order.txt').decode().split()
  assert set(order)==set(truth) and len(order)==len(truth)
  actual=dict(zip(truth[:-1],truth[1:]));runs=[];length=1
  for a,b in zip(order[:-1],order[1:]):
   if actual.get(a)==b:length+=1
   else:runs.append(length);length=1
  runs.append(length)
  records.append(dict(method=method,case=case,role=('exploratory post-hoc cross-validation' if method=='exploratory shadow CV' else 'development' if method=='boundary repair' and case=='real1_27' else 'frozen heldout after prior aggregate exposure' if method=='boundary repair' else 'fixed-method reconstruction, scored post-hoc'),fragments=len(truth),correct_adjacencies=sum(actual.get(a)==b for a,b in zip(order[:-1],order[1:])),possible_adjacencies=len(truth)-1,longest_correct_run_fragments=max(runs),fragments_in_correct_runs_at_least3=sum(n for n in runs if n>=3),perfect_page=order==truth,prediction_sha256=h))
(BASE/'posthoc-assessment.json').write_text(json.dumps(records,indent=2)+'\n');print(json.dumps(records,indent=2))

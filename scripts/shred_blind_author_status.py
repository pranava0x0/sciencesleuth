"""Read-only progress snapshot; does not open reference orders or alter jobs."""
from pathlib import Path
import json,datetime,re,subprocess
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-blind';rows=[]
for folder,case in [('author-runs','real1_27'),('author-runs','real3_39'),('author-runs','real1missing_25'),('author-sanitized-runs','real3_39')]:
 d=B/folder/case;log=d/'stdout.log';s=log.read_text() if log.exists() else '';matches=re.findall(r'Detect words on solution: (\d+) / (\d+)',s);r=dict(folder=folder,case=case,started=(d/'run-manifest.json').exists(),approximate_progress=[int(x) for x in matches[-1]] if matches else None,prediction_saved=(d/'prediction.json').exists(),score_saved=(d/'score.json').exists())
 if r['score_saved']:r['score']=json.loads((d/'score.json').read_text())
 rows.append(r)
ps=subprocess.check_output(['ps','-Ao','pid,%cpu,rss,etime,command'],text=True);processes=[line.strip() for line in ps.splitlines() if '/author-build/solver ' in line or '/author-sanitized-build/solver ' in line]
r=dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),note='Progress counter has an upstream unsynchronized OpenMP increment; approximate and not a performance score. Inputs/source/method unchanged while running.',rows=rows,processes=processes)
(B/'author-job-status.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))

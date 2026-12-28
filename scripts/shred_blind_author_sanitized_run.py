"""Run patched pinned author solver on fragment-only directories, score separately.

Separate sanitized source replica. Same author-recommended fixed parameters; no selection using our scores.
No author answer-key access or internal scoring. Never call mode3/benchmark.
"""
from pathlib import Path
import argparse,subprocess,json,hashlib,os,time,re,zipfile,shutil
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-blind';BINARY=BASE/'author-sanitized-build/solver';OUT=BASE/'author-sanitized-runs';OUT.mkdir(parents=True,exist_ok=True)
CONFIGS={'real1_27':dict(filter_rate=.2,candidate_factor=5),'real2_56':dict(filter_rate=.5,candidate_factor=3),'real3_39':dict(filter_rate=.6,candidate_factor=5)}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(case):
 out=OUT/case;out.mkdir(parents=True,exist_ok=True);runtime=out/'runtime';(runtime/'data/stripes').mkdir(parents=True,exist_ok=True)
 target=runtime/'data/stripes'/case
 if not target.exists():target.symlink_to(BASE/'inputs'/case,target_is_directory=True)
 models=runtime/'data/tesseract_model'
 if not models.exists():models.symlink_to(BASE/'author-sanitized-src/data/tesseract_model',target_is_directory=True)
 assert all(p.suffix=='.png' and p.stem.isdigit() for p in target.iterdir())
 cfg=CONFIGS[case];text,n=case.split('_');command=[str(BINARY),'-t',text,'-n',n,'-c','2','-m','2','-s','10000','-r','--word_conf_thres','70','--lambda0','.5','--lambda1','.7','--u_a','1','--filter_rate',str(cfg['filter_rate']),'--candidate_factor',str(cfg['candidate_factor'])]
 env=dict(os.environ,OMP_NUM_THREADS='4',OMP_THREAD_LIMIT='4')
 m=dict(case=case,command=command,source_commit='2ad2736cb11c369a79dd6b3bc545371974906ef6',binary_sha256=sha(BINARY),patch_sha256=sha(BASE/'author-sanitized-src/sanitization.patch'),created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),input_sha256={p.name:sha(p) for p in target.iterdir()},published_parameter_protocol='README physical-case recommendations, 10000 samples, deterministic seed20261218; no fit to our scores',prior_exposure='Replication with hardcoded unused example branch removed; prior aggregate real3 baseline/edge-repair scores known. No real3 answer order fed to either binary. Original pilot binary run preserved separately.',sanitization_preparation_sha256=sha(BASE/'author-sanitized-src/preparation.json'))
 (out/'run-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
 with (out/'stdout.log').open('w') as log:
  p=subprocess.run(command,cwd=runtime,env=env,stdout=log,stderr=subprocess.STDOUT)
 if p.returncode:raise SystemExit(f'{case} failed: {p.returncode}')
 matches=re.findall(r'Composed order: ([\d ]+)',(out/'stdout.log').read_text());assert matches
 orders=[[int(x) for x in v.split()] for v in matches]
 pred=dict(case=case,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),run_manifest_sha256=sha(out/'run-manifest.json'),stages=orders,predicted_order=[str(x) for x in orders[-1]],fragment_ids=[str(x) for x in range(int(n))])
 assert sorted(orders[-1])==list(range(int(n)))
 (out/'prediction.json').write_text(json.dumps(pred,indent=2)+'\n');print('PREDICTED',case,flush=True)
def score(case):
 out=OUT/case;p=out/'prediction.json';pred=json.loads(p.read_text())
 with zipfile.ZipFile(BASE/'DocDataset.zip') as z:truth=z.read(f'DocDataset/stripes/{case}/order.txt').decode().split()
 edges=set(zip(truth[:-1],truth[1:]));order=pred['predicted_order'];assert set(order)==set(truth)
 report=dict(case=case,correct=len(edges&set(zip(order[:-1],order[1:]))),total=len(edges),prediction_sha256=sha(p),scored_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),truth_sha256=hashlib.sha256(' '.join(truth).encode()).hexdigest(),stage_correct=[len(edges&set(zip([str(x) for x in st[:-1]],[str(x) for x in st[1:]]))) for st in pred['stages']])
 (out/'score.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['run','score']);p.add_argument('--case',choices=list(CONFIGS));a=p.parse_args()
 for case in ([a.case] if a.case else CONFIGS):
  (run if a.mode=='run' else score)(case)
if __name__=='__main__':main()

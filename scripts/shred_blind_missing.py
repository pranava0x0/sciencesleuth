"""Prespecified physical missing-strip sensitivity; solver never sees answers.

Use the saved filenames-only prescription, identical pinned author binary and
real1 README settings. Score only original adjacencies with both pieces present.
An unavoidable bridge across missing material is never a recovered adjacency.
"""
from pathlib import Path
import json,argparse,subprocess,os,re,zipfile,hashlib,time
from shred_blind_author_run import BASE,BINARY,OUT,sha
NAME='real1missing_25';CASE='real1_27'
def run():
 specpath=OUT/'missing-prespec.json';spec=json.loads(specpath.read_text());out=OUT/NAME;out.mkdir(parents=True,exist_ok=True);runtime=out/'runtime';target=runtime/'data/stripes'/NAME;target.mkdir(parents=True,exist_ok=True)
 mapping=spec['renaming'];assert len(mapping)==25 and not(set(mapping.values())&set(spec['removed_fragment_ids']))
 for new,old in mapping.items():
  dest=target/(new+'.png')
  if not dest.exists():dest.symlink_to(BASE/'inputs'/CASE/(old+'.png'))
 assert set(p.name for p in target.iterdir())=={n+'.png' for n in mapping}
 models=runtime/'data/tesseract_model'
 if not models.exists():models.symlink_to(BASE/'author-blind-src/data/tesseract_model',target_is_directory=True)
 command=[str(BINARY),'-t','real1missing','-n','25','-c','2','-m','2','-s','10000','-r','--word_conf_thres','70','--lambda0','.5','--lambda1','.7','--u_a','1','--filter_rate','.2','--candidate_factor','5']
 m=dict(case=NAME,source_case=CASE,prespec_sha256=sha(specpath),binary_sha256=sha(BINARY),patch_sha256=sha(BASE/'author-blind-src/blind.patch'),command=command,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),source_script_sha256=sha(Path(__file__)),input_sha256={p.name:sha(p) for p in target.iterdir()},protocol='Prespecified two missing fragments, random renaming; no answer-key read during reconstruction, published real1 parameters unchanged.')
 (out/'run-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
 with (out/'stdout.log').open('w') as log:p=subprocess.run(command,cwd=runtime,env=dict(os.environ,OMP_NUM_THREADS='4',OMP_THREAD_LIMIT='4'),stdout=log,stderr=subprocess.STDOUT)
 if p.returncode:raise SystemExit(f'Author missing-strip run exit{p.returncode}')
 matches=re.findall(r'Composed order: ([\d ]+)',(out/'stdout.log').read_text());assert matches
 stages=[[str(x) for x in v.split()] for v in matches];order=stages[-1];assert set(order)==set(mapping) and len(order)==25
 pred=dict(case=NAME,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),run_manifest_sha256=sha(out/'run-manifest.json'),predicted_order=order,original_fragment_order=[mapping[x] for x in order],stages=stages)
 (out/'prediction.json').write_text(json.dumps(pred,indent=2)+'\n');print('PREDICTED',NAME,flush=True)
def score():
 out=OUT/NAME;p=out/'prediction.json';pred=json.loads(p.read_text());spec=json.loads((OUT/'missing-prespec.json').read_text());order=pred['original_fragment_order'];kept=set(spec['renaming'].values());assert set(order)==kept
 with zipfile.ZipFile(BASE/'DocDataset.zip') as z:truth=z.read(f'DocDataset/stripes/{CASE}/order.txt').decode().split()
 edges={(a,b) for a,b in zip(truth[:-1],truth[1:]) if a in kept and b in kept};prededges=set(zip(order[:-1],order[1:]));report=dict(case=NAME,correct_original_adjacencies=len(edges&prededges),testable_original_adjacencies=len(edges),predicted_adjacent_pairs=len(prededges),unscored_true_adjacencies_due_to_missing=26-len(edges),prediction_sha256=sha(p),scored_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),interpretation='Controlled missing-piece sensitivity on same physical page; no bridge over missing material credited, no content regenerated.')
 (out/'score.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['run','score']);a=p.parse_args();(run if a.mode=='run' else score)()

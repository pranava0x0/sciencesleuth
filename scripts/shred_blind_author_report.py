"""Own numerical report; no author code, binary or strip photographs published.

Only already scored predictions are assessed. Missing runs stay pending, never
zero accuracy. Development, frozen holdout and published-method ports separated.
"""
from pathlib import Path
import json,hashlib,zipfile,datetime
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-blind';O=B/'public-result';clean=B/'author-sanitized-runs/real3_39/score.json'
assert clean.exists(),'Wait for the sanitized real3 replica score; no pending run treated as failure'
O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
isolation=read(B/'author-sanitized-src/isolation-audit.json')
assert read(B/'author-sanitized-runs/real3_39/run-manifest.json')['binary_sha256']==isolation['binary_sha256'],'Scored replica binary differs from audited binary'
rows=[]
for folder,case,role in [('author-runs','real1_27','Development-page published-method port; original binary contained an unused manual example branch.'),('author-runs','real3_39','Published-method port on real3; original binary contained an unused 27 piece example branch, not executed by mode2.'),('author-sanitized-runs','real3_39','Separate source-sanitized fixed-parameter replica; manual/reference modes disabled; prior aggregate exposure and initial-run result known.'),('author-runs','real1missing_25','Prespecified missing-piece sensitivity on the same development page, not an independent document.')]:
 d=B/folder/case;p=d/'prediction.json';s=d/'score.json';r=dict(folder=folder,case=case,role=role,status='scored' if s.exists() else 'pending; no accuracy claimed')
 if s.exists():
  pred=read(p);report=read(s);assert report['prediction_sha256']==sha(p);order=pred.get('original_fragment_order',pred['predicted_order']);source_case='real1_27' if 'missing' in case else case
  with zipfile.ZipFile(B/'DocDataset.zip') as z:truth=z.read(f'DocDataset/stripes/{source_case}/order.txt').decode().split()
  kept=set(order);edges={(a,b) for a,b in zip(truth[:-1],truth[1:]) if a in kept and b in kept};correct=[(a,b) in edges for a,b in zip(order[:-1],order[1:])];longest=run=1;in_runs=0
  for value in correct:
   if value:run+=1
   else:
    if run>=3:in_runs+=run
    longest=max(longest,run);run=1
  if run>=3:in_runs+=run
  longest=max(longest,run);r.update(score=report,prediction_sha256=sha(p),run_manifest=read(d/'run-manifest.json'),correct_directed_adjacencies=sum(correct),testable_original_adjacencies=len(edges),longest_correct_run_fragments=longest,fragments_in_correct_runs_at_least3=in_runs,complete_page_recovered=(case==source_case and sum(correct)==len(truth)-1))
 rows.append(r)
baseline=read(B/'posthoc-assessment.json');frozen=read(B/'edge-repair/frozen.json');fig,axs=plt.subplots(1,3,figsize=(12,4.2))
train=next(x for x in baseline if x['method']=='boundary repair' and x['case']=='real1_27');axs[0].barh([0],[train['correct_adjacencies']/train['possible_adjacencies']],color='#aaa');axs[0].set_yticks([0],['real1 development']);axs[0].text(.02,0,'19/26',va='center',color='white');axs[0].set_title('Development only',loc='left',fontsize=11)
for i,case in enumerate(['real2_56','real3_39']):
 br=next(x for x in baseline if x['method']=='boundary repair' and x['case']==case);old=next(x for x in baseline if x['method']=='texture baseline' and x['case']==case);axs[1].barh(i+.14,br['correct_adjacencies']/br['possible_adjacencies'],height=.25,color='#146d76');axs[1].barh(i-.14,old['correct_adjacencies']/old['possible_adjacencies'],height=.25,color='#b5bbc2');axs[1].text(br['correct_adjacencies']/br['possible_adjacencies']+.015,i+.14,f"{br['correct_adjacencies']}/{br['possible_adjacencies']}",va='center',fontsize=9)
axs[1].set_yticks([0,1],['real2','real3']);axs[1].set_title('Frozen repair: 10/93 held-out joins',loc='left',fontsize=11)
port=[x for x in rows if x['case']=='real3_39']
for i,r in enumerate(port):
 if r['status']=='scored':
  v=r['correct_directed_adjacencies']/r['testable_original_adjacencies'];axs[2].barh(i,v,color='#146d76' if r['folder'].startswith('author-sanitized') else '#aaa');axs[2].text(.02,i,f"{r['correct_directed_adjacencies']}/{r['testable_original_adjacencies']}",va='center',color='white' if v>.15 else 'black')
axs[2].set_yticks(range(len(port)),['initial port','sanitized replica']);axs[2].set_title('Published-method real3 reproduction',loc='left',fontsize=11)
for ax in axs:ax.set_xlim(0,1);ax.invert_yaxis();ax.spines[['top','right']].set_visible(False);ax.grid(axis='x',alpha=.15);ax.set_xlabel('Correct directed adjacency fraction',fontsize=9)
fig.suptitle('Physical strip benchmark: keep development, holdout and reproduction distinct',x=.01,ha='left',fontsize=12);fig.text(.01,.01,'Own measured counts on authors-labelled physical puzzles; presegmented/upright fragments. Missing-piece sensitivity is the same page. No forensic-custody claim.',fontsize=8);fig.tight_layout(rect=(0,.07,1,.94));fig.savefig(O/'comparison.svg');fig.savefig(O/'comparison.png',dpi=160);plt.close(fig)
result=dict(title='Physical strip benchmark: frozen holdout and published-method port',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),dataset=dict(source='Authors label three physically shredded puzzles; presegmented, upright fragment images. No identified real-world case or chain of custody.',archive_sha256=sha(B/'DocDataset.zip')),strict_frozen_holdout=dict(correct=10,total=93,rate=10/93,earlier_texture_global_correct=4,earlier_raw_edge_correct=3,development_correct=19,development_total=26,development_must_not_be_pooled=True,protocol=frozen),earlier_assessment=baseline,published_method_runs=rows,source_sanitization_audit=read(B/'author-sanitized-src/isolation-audit.json'),ocr_model_audit=read(B/'ocr-model-audit.json'),missing_prespec=read(B/'author-runs/missing-prespec.json'),interrupted_case=read(B/'author-runs/real2_56/interrupted.json'),limitations=['Three author-labelled physical documents are a small convenience benchmark, not forensic reliability.','Correct directed ordering does not verify vertical registration, readability or transcription; ordering runs are not recovered text.','Initial source contained an unused manual example branch; do not call that binary entirely reference-free. Separate sanitized replica removes it.','Port uses modern dependencies and fixed seeded sampling, differing from authors’ 2019 runtime; no parameter was tuned using these author-run scores.','Shadow-feature cross-validation is post-hoc, and remains separate from the frozen 10/93 result.','Missing two strips is a controlled sensitivity experiment on real1, not a new held-out document; bridges across missing content are never credited.','Dataset image redistribution rights were not established; this public package publishes own numerical measurements only.'],sources=[dict(title='LSU DocReassembly project/dataset',url='https://www.ece.lsu.edu/xinli/DocReassembly/index.html'),dict(title='Liang and Li 2019 implementation',url='https://github.com/xmlyqing00/DocReassembly')],artifacts=dict(chart_svg='comparison.svg',chart_png='comparison.png'),rights='Own numerical measurements/charts only; no upstream source, binaries, model files or strip photographs redistributed.')
(O/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(O)

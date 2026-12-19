"""Separate post-hoc provenance-control report; original Lisht trial retained."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';D=B/'lisht-two';N=D/'negative-controls-v2';O=N/'public-result';O.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
original=read(D/'assessment.json');extra=read(N/'assessment.json');freeze=read(N/'freeze.json');prepared=read(N/'prepared.json');rows=[]
for r in [x for x in original['records'] if x['role']=='target']:
 i=r['target_index'];old=[x for x in original['records'] if x['role']=='external comparison' and x['target_index']==i];new=[x for x in extra['records'] if x['target_index']==i];assert len(old)==len(new)==5;rows.append(dict(label=f'P{i+1}',target_unchanged=r,original_lisht_comparisons=old,additional_distinct_date_place_controls=new))
fig,axs=plt.subplots(1,3,figsize=(12,4.1),sharey=True)
for i,row in enumerate(rows):
 groups=[([row['target_unchanged']],'#146d76',45), (row['original_lisht_comparisons'],'#b5bbc2',24),(row['additional_distinct_date_place_controls'],'#c47b22',28)]
 for group,color,size in groups:
  axs[0].scatter([x['saved_geometry_pose']['geometry_score'] for x in group],[i]*len(group),c=color,s=size,zorder=3 if color=='#146d76' else 2)
  for ax,band in zip(axs[1:],['physical-scale-matched','native-fine-band']):
   vals=[x['variants'][band]['fiber_combined_correlation'] for x in group];vals=[v for v in vals if v is not None];ax.scatter(vals,[i]*len(vals),c=color,s=size,zorder=3 if color=='#146d76' else 2)
for ax,title in zip(axs,['Saved silhouette fit','Primary fiber-sensitive contrast','Finer-band diagnostic']):ax.set_title(title,loc='left',fontsize=10);ax.grid(axis='x',alpha=.15);ax.spines[['top','right']].set_visible(False)
axs[0].set_yticks(range(4),[r['label'] for r in rows]);axs[0].invert_yaxis();axs[0].set_xlabel('Normalized contact, not accuracy',fontsize=9)
for ax in axs[1:]:ax.set_xlim(-1,1);ax.axvline(0,c='#aaa',lw=.6);ax.set_xlabel('Correlation at saved pose',fontsize=9)
fig.suptitle('Post-hoc control audit: original Lisht target poses unchanged',x=.01,ha='left',fontsize=12);fig.text(.01,.035,'Teal: original candidate. Gray: same-site Lisht comparisons, not proven nonjoins. Orange: Coptic Thebes ca.600 controls, five per candidate.',fontsize=8);fig.text(.01,.008,'New controls use lower-resolution originals and approximate framed-photo density normalization. Small post-hoc population; no calibrated authentication probability.',fontsize=8);fig.tight_layout(rect=(0,.11,1,.94));fig.savefig(O/'comparison.svg');fig.savefig(O/'comparison.png',dpi=160);plt.close(fig)
result=dict(title='Post-hoc distinct-date/place papyrus control audit',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Additional controls after original target results; target poses and measurements unchanged. Not a fresh validation.',question=freeze['question'],protocol=freeze,source_preparation=prepared,original_target_assessment_sha256=sha(D/'assessment.json'),additional_assessment_sha256=sha(N/'assessment.json'),results=rows,limitations=freeze['limitations']+['The original same-site Lisht comparison pieces might share an ancient document; do not treat them as proven negative joins.','Different chronology/script and lower source resolution make the added Coptic controls a stress test, not a representative real-world false-positive population.','Positive fiber-sensitive contrast can reflect local appearance or resampling; it is not identification of individual continuous fibers.','No source words or missing material reconstructed; all original target candidates remain unverified.'],sources=[dict(title='Lisht target09.180.537a,b',url='https://www.metmuseum.org/art/collection/search/546510'),dict(title='Coptic Thebes controls14.1.548.7a–m',url='https://www.metmuseum.org/art/collection/search/479343'),dict(title='Original Lisht comparison15.3.1136',url='https://www.metmuseum.org/art/collection/search/546511'),dict(title='Original Lisht comparison15.3.1137',url='https://www.metmuseum.org/art/collection/search/546512'),dict(title='Met CC0 policy',url='https://www.metmuseum.org/hubs/open-access')],rights='Met source photographs and metadata are Public Domain/CC0. Chart is our own numerical measurements.',artifacts=dict(chart_svg='comparison.svg',chart_png='comparison.png'))
(O/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(O)

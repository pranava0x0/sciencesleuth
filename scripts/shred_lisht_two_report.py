"""Retain all four native Lisht candidates and twenty matched comparisons."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_lisht_two_test import pad3
from shred_met_join import scaled
from shred_met_texture import load,turn
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';D=B/'lisht-two';O=D/'public-result';O.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canvas(a,b,pose):
 a=turn(a,pose['angle_degrees']);x,y=np.round(pose['translation_xy']).astype(int);lo=np.array([min(0,x)-10,min(0,y)-10]);hi=np.array([max(b.shape[1],x+a.shape[1])+10,max(b.shape[0],y+a.shape[0])+10]);out=np.ones((*tuple((hi-lo)[::-1]),3),np.uint8)*237;occ=np.zeros(out.shape[:2],bool);ov=occ.copy()
 for im,offset in [(b,-lo),(a,np.array([x,y])-lo)]:
  xx,yy=offset;m=im[:,:,3]>127;cut=out[yy:yy+im.shape[0],xx:xx+im.shape[1]];old=occ[yy:yy+im.shape[0],xx:xx+im.shape[1]];ov[yy:yy+im.shape[0],xx:xx+im.shape[1]]|=old&m;cut[m]=im[:,:,:3][m];old|=m
 out[ov]=[210,65,70];return out
f=read(D/'freeze.json');j=read(D/'assessment.json');p=read(D/'prepared.json');c=read(D/'native-controls.json');rows=[]
for r in [x for x in j['records'] if x['role']=='target']:
 ds=[x for x in j['records'] if x['role']=='external comparison' and x['target_index']==r['target_index']];assert len(ds)==5;rows.append(dict(label=f'P{r["target_index"]+1}',candidate=r,comparisons=ds))
fig,axs=plt.subplots(1,3,figsize=(11,3.8),sharey=True)
for i,row in enumerate(rows):
 r=row['candidate'];ds=row['comparisons'];axs[0].scatter([d['saved_geometry_pose']['geometry_score'] for d in ds],[i]*5,c='#b5bbc2',s=25);axs[0].scatter(r['saved_geometry_pose']['geometry_score'],i,c='#146d76',s=45,zorder=3)
 for ax,variant in zip(axs[1:],['physical-scale-matched','native-fine-band']):
  vals=[d['variants'][variant]['fiber_combined_correlation'] for d in ds];vals=[x for x in vals if x is not None];ax.scatter(vals,[i]*len(vals),c='#b5bbc2',s=25);v=r['variants'][variant]['fiber_combined_correlation']
  if v is None:ax.text(-.57,i,'insufficient support',fontsize=8,color='#555',va='center')
  else:ax.scatter(v,i,c='#146d76',s=45,zorder=3)
for ax,title in zip(axs,['Saved silhouette fit','Native physical-scale fiber band','Native finer fiber band']):ax.set_title(title,fontsize=10,loc='left');ax.grid(axis='x',alpha=.15);ax.spines[['top','right']].set_visible(False)
axs[0].set_yticks(range(len(rows)),[r['label'] for r in rows]);axs[0].invert_yaxis();axs[0].set_xlabel('Normalized contact, not accuracy',fontsize=9)
for ax in axs[1:]:ax.set_xlim(-.6,.6);ax.axvline(0,c='#aaa',lw=.6);ax.set_xlabel('Correlation at saved native pose',fontsize=9)
fig.suptitle('Lisht: four actual detached pieces, five comparisons each',x=.01,ha='left',fontsize=12);fig.text(.01,.01,'Teal: unverified candidate. Gray: area-matched external Lisht comparisons. Both fiber bands prespecified. No new words reconstructed.',fontsize=8);fig.tight_layout(rect=(0,.07,1,.94));fig.savefig(O/'comparison.svg');fig.savefig(O/'comparison.png',dpi=160);plt.close(fig)
fig,axs=plt.subplots(4,2,figsize=(11,20));anchor=pad3(load(D/f['anchor']))
for ar,row in zip(axs,rows):
 records=[row['candidate'],max(row['comparisons'],key=lambda x:x['saved_geometry_pose']['geometry_score'])]
 for ax,r,title in zip(ar,records,['Unverified detached-to-main candidate','Strongest geometric comparison']):
  b=pad3(scaled(load(D/r['partner']),r['partner_scale']));im=canvas(anchor,b,r['native_pose']);ax.imshow(im);ax.axis('off');v=r['variants']['physical-scale-matched']['fiber_combined_correlation'];value='insufficient' if v is None else f'{v:+.3f}';ax.set_title(row['label']+' '+title+f"\ncontour {r['saved_geometry_pose']['geometry_score']:.3f}; primary fiber {value}",fontsize=10)
fig.suptitle('Lisht source pixels at saved poses — hypotheses, not confirmed joins',fontsize=12);fig.text(.01,.01,'Met 09.180.537a and external Lisht papyri, CC0. Original pixels; crop/mask/rotation/rescaling only. Gray unknown; red overlap. Display translation rounded≤0.5px.',fontsize=8);fig.tight_layout(rect=(0,.03,1,.97));fig.savefig(O/'source-pixel-comparisons.png',dpi=125);plt.close(fig)
result=dict(title='Four authentic Lisht detached-to-main join hypotheses',status='Exploratory verification, not confirmed historical recovery',question=f['question'],protocol=f,assessment_sha256=sha(D/'assessment.json'),all_geometry_proposals_sha256=sha(D/'geometry.json'),source_patch_provenance=p['records'],known_same_object_controls=p['same_object_controls'],digital_measurement_controls=c,results=rows,interpretation='Silhouette fit and fiber-sensitive contrast are separate measured features, not calibrated authentication probabilities. Stronger values than a few comparisons do not establish a physical join. Every candidate and comparison is retained.',limitations=f['limitations']+['The original comparisons come from other accessions/seasons at the same Lisht pyramid-temple site. They are not proven nonjoins; a shared ancient document cannot be excluded. No negative-control accuracy or false-positive rate follows.','The support threshold can create a sharp eligible/ineligible boundary; a missing value is not zero correlation or a disproof of adjacency.','Digital sanity controls include displaced correlations as high as 0.435 and one reversed finer-band aligned/displaced comparison. They are not physical-recovery accuracy.','No scholar novelty claim follows limited source searching; no expert has authenticated the proposed placements.'],no_words_reconstructed=True,sources=[dict(title='Two papyrus fragments, 09.180.537a,b',url='https://www.metmuseum.org/art/collection/search/546510'),dict(title='Nine fragments of hieratic text, 15.3.1136',url='https://www.metmuseum.org/art/collection/search/546511'),dict(title='Seven papyrus fragments, 15.3.1137',url='https://www.metmuseum.org/art/collection/search/546512'),dict(title='Met Collection API documentation',url='https://metmuseum.github.io/'),dict(title='Met CC0 Open Access policy',url='https://www.metmuseum.org/hubs/open-access')],rights='Met photographs and metadata are marked Public Domain/CC0; montages show source pixels with stated transformations.',artifacts=dict(chart_svg='comparison.svg',chart_png='comparison.png',source_pixels='source-pixel-comparisons.png'))
(O/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(O)

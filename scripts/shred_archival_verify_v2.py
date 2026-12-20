"""Frozen comparative geometry test for a published probable historical join.

Known control guided development. Constraints and decoys are frozen before target
execution. Front-only fitting; save prediction before reverse-face assessment.
Source photographs and masks only. No OCR, text guessing, or image inpainting.
"""
from pathlib import Path
import argparse,json,hashlib,datetime
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_contact import canonical,down,evaluate,placed,transfer,OUT,UNIT
OUT=OUT/"verification-v2";OUT.mkdir(exist_ok=True)
HERE=Path(__file__).parent
AS146='MS-TS-AS-00146-00092';NS324='MS-TS-NS-00324-00111';AS155='MS-TS-AS-00155-00259';TS20='MS-TS-00020-00137'
CONFIG={
 'known_control':dict(a=AS146,b=NS324,angle_center=180.,reflection=True,exclude_original_top=True,edge_selector=None),
 'known_control_decoy_letter':dict(a=AS146,b=TS20,angle_center=180.,reflection=True,exclude_original_top=True,edge_selector=None),
 'known_control_decoy_account':dict(a=AS146,b=AS155,angle_center=180.,reflection=True,exclude_original_top=True,edge_selector=None),
 'proposed_letter_join':dict(a=AS155,b=TS20,angle_center=0.,reflection=True,exclude_original_top=False,edge_selector='left'),
 'proposed_decoy_large_calendar':dict(a=AS155,b=NS324,angle_center=0.,reflection=True,exclude_original_top=False,edge_selector='left'),
 'proposed_decoy_small_calendar':dict(a=AS155,b=AS146,angle_center=0.,reflection=True,exclude_original_top=False,edge_selector='left')}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes():return {n:digest(HERE/n) for n in ['shred_archival_verify_v2.py','shred_archival_contact.py','shred_archival_join.py','shred_archival_geometry.py']}
def freeze():
 p=OUT/'verification-freeze.json'
 if p.exists():raise SystemExit('Existing freeze retained; refusing overwrite.')
 r=dict(phase_correction='Version1 target prior wrongly treated AS155recto accounts and20.137recto letter as same physical face. PGP5537 explicitly puts20.137accounts onverso; correct target requires reflection. Preserve allv1 results as invalid-sidedness exploratory run. This v2 is a catalog correction after v1 score/source-photo exposure, not a fresh untouched test.',created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),purpose='Verification of published probable join, not original discovery; known-control development and earlier failed target-profile search already occurred.',solver_hashes=hashes(),configurations=CONFIG,protocol=dict(angle_window_degrees=10,angle_step_degrees=.5,scale_fixed=1.,native_pixels_per_grid_pixel=UNIT,contact_tolerance_grid_pixels=1.25,maximum_small_fragment_overlap_fraction=.005,rank='Front selected tear-boundary contact count only; no reverse refit or ranking.',selection='All translations via FFT; top5 nonmaximum-suppressed positions per angle; retain highest front contact acrossangles. Source-visible original page-edge priors fixed per fragment.',decoys='Other cataloged document family among acquired fragments, with no recorded join to A; small comparison set, not population false-positive calibration.'),prior_exposure='Published known-control identity, photos, manual grid and calibrated corner candidates examined. Target prior is published probablejoin; initial earlier cardinal-profile search was unsuccessful. PGP5537 and5448 were opened for sidedness verification after v1, exposing their catalog descriptions and some transcript text in the tool result. No transcription or target composite enters solver features or pose selection.')
 p.write_text(json.dumps(r,indent=2)+'\n');print('FROZEN',r['created_utc'],flush=True)
def predict(name):
 f=json.loads((OUT/'verification-freeze.json').read_text());assert f['solver_hashes']==hashes(),'Frozen source changed';c=CONFIG[name];ai,bi=c['a'],c['b'];a,av,sa=canonical(ai);b,bv,sb=canonical(bi);a=down(a,sa);av=down(av,sa);b=down(b,sb);bv=down(bv,sb);cs=[]
 for angle in np.arange(c['angle_center']-10,c['angle_center']+10.01,.5):cs.extend(evaluate(a,b,angle,c['reflection'],top=5,scale=1.,rank='contact',exclude_original_top=c['exclude_original_top'],edge_selector=c['edge_selector']))
 cs.sort(key=lambda x:x['front_contact_pixels'],reverse=True);result=dict(name=name,config=c,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),freeze_sha256=digest(OUT/'verification-freeze.json'),top_front_candidates=cs[:20],candidate_count=len(cs))
 p=OUT/(name+'-front-prediction.json');assert not p.exists(),'Existing prediction retained';p.write_text(json.dumps(result,indent=2)+'\n');print('PREDICTED',name,cs[0],flush=True)
def assess(name):
 p=OUT/(name+'-front-prediction.json');r=json.loads(p.read_text());c=r['config'];a,av,sa=canonical(c['a']);b,bv,sb=canonical(c['b']);a=down(a,sa);av=down(av,sa);b=down(b,sb);bv=down(bv,sb);best=dict(r['top_front_candidates'][0]);back=transfer(av,bv,best,exclude_original_top=c['exclude_original_top'],edge_selector=c['edge_selector']);best.update(back);record=dict(name=name,front_prediction_sha256=digest(p),assessed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),config=c,best_front_pose_and_transferred_back=best,caveat='Back silhouette agreement checks measurement consistency; calibrated outlines are correlated and do not independently establish common historical document.')
 (OUT/(name+'-assessment.json')).write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True)
 fig,axs=plt.subplots(1,2,figsize=(9,7))
 for ax,(aa,bb),title in zip(axs,[placed(a,b,best),placed(av,bv,best)],['Fitted front silhouettes','Same pose on photographed reverse']):
  rgb=np.ones((*aa.shape,3));rgb[aa]=[.88,.5,.2];rgb[bb]=[.2,.55,.8];rgb[aa&bb]=[.8,.1,.2];ax.imshow(rgb);ax.set_title(title);ax.axis('off')
 fig.suptitle(name.replace('_',' ')+' — frozen comparative geometry test');fig.tight_layout();fig.savefig(OUT/(name+'-silhouettes.png'),dpi=150);plt.close(fig)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','predict','assess']);p.add_argument('--name',choices=list(CONFIG));a=p.parse_args()
 if a.mode=='freeze':freeze()
 else:
  for name in ([a.name] if a.name else CONFIG):(predict if a.mode=='predict' else assess)(name)

"""Known-control verification using photographed rulers and writing orientation.

Explicit exploratory priors: AS146.92r/NS324.111v are the published joined faces;
calendar writing is opposite by 180deg. This is not blind join discovery.
No reverse-face adjustment is permitted after front fitting.
"""
import json,hashlib,datetime
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_contact import canonical,down,evaluate,placed,transfer,OUT,UNIT
AI='MS-TS-AS-00146-00092';BI='MS-TS-NS-00324-00111'
a,av,sa=canonical(AI);b,bv,sb=canonical(BI);a=down(a,sa);av=down(av,sa);b=down(b,sb);bv=down(bv,sb)
cs=[]
for scale in np.arange(.94,1.061,.01):
 for angle in np.arange(170,190.01,.5):cs.extend(evaluate(a,b,angle,True,top=5,scale=scale,rank='contact',exclude_original_top=True))
 print('ruler-scale',round(scale,3),'complete',flush=True)
cs.sort(key=lambda c:c['front_contact_pixels'],reverse=True)
for c in cs[:30]:c.update(transfer(av,bv,c,exclude_original_top=True))
fig,axs=plt.subplots(2,3,figsize=(12,12))
for ax,c in zip(axs.ravel(),cs[:6]):
 aa,bb=placed(a,b,c);rgb=np.ones((*aa.shape,3));rgb[aa]=[.88,.5,.2];rgb[bb]=[.2,.55,.8];rgb[aa&bb]=[.8,.1,.2];ax.imshow(rgb);ax.set_title(f"scale{c['scale']:.2f} angle{c['angle_degrees']:.1f}\nfront{c['front_contact_pixels']:.0f} back{c['back_contact_pixels']}");ax.axis('off')
fig.suptitle('Known join; exploratory ruler/writing-orientation constrained verification');fig.tight_layout();fig.savefig(OUT/'control-constrained.png',dpi=150);plt.close(fig)
result=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),a=AI,b=BI,role='Exploratory verification of published known join after source-image manual inspection; not blind discovery.',source_priors='Source centimeter rulers imply near equal native pixels/cm; published joined faces are AS146.92r and NS324.111v, writing orientation gives reflection plus near180deg in canonical recto frame. Exclude AS146.92 original straight top edge (top12% of cropped silhouette) from tear-contact scoring on both faces; visually identified original page edge, not an unknown tear.',search=dict(scale_range=[.94,1.06],scale_step=.01,angle_range=[170,190],angle_step_degrees=.5,maximum_overlap_fraction_small_area=.005,contact_tolerance_native_px=1.25*UNIT),candidate_count=len(cs),top_candidates=cs[:30],source_sha256=hashlib.sha256(open(__file__,'rb').read()).hexdigest())
(OUT/'control-constrained.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(cs[:3]),flush=True)

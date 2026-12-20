"""Compact own-measurement comparison chart; embeds no archive photograph.

Uses corrected-sidedness v2 results. Contact fractions are not recovery accuracy.
"""
import json,hashlib
from pathlib import Path
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_geometry import OUT
D=OUT/'verification-v2'
NAMES=[('known_control','Published known join'),('known_control_decoy_letter','Other letter/account fragment'),('known_control_decoy_account','Other account/letter fragment'),('proposed_letter_join','Published probable join'),('proposed_decoy_large_calendar','Other large calendar fragment'),('proposed_decoy_small_calendar','Other small calendar fragment')]
rows=[]
for name,label in NAMES:
 p=D/(name+'-assessment.json');r=json.loads(p.read_text());c=r['best_front_pose_and_transferred_back'];rows.append(dict(name=name,label=label,source_assessment_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),a=r['config']['a'],b=r['config']['b'],front_contacts=c['front_contact_pixels'],front_fraction=c['front_contact_fraction'],reverse_contacts=c['back_contact_pixels'],reverse_fraction=c['back_contact_fraction'],front_orientation_diversity=c['front_diverse_contact_pixels']))
result=dict(conclusion='The frozen silhouette-contact method did not distinguish the proposed letter join from the larger comparison fragment. It is not independent confirmation of the published probable join.',metric='Fraction of selected A tear-boundary pixels within15 native-scan pixels of B boundary, permitting at most0.5% of smaller-piece area overlap. Not reconstruction accuracy or probability of common document.',protocol='Corrected catalog-sidedness v2; source/writing/ruler priors fixed, front fitted only and saved before reverse assessment. Reverse outlines are correlated after same-object calibration.',rows=rows,sources=['https://geniza.princeton.edu/en/documents/25632/','https://geniza.princeton.edu/en/documents/41726/','https://geniza.princeton.edu/en/documents/16814/','https://geniza.princeton.edu/en/documents/5537/'],image_note='This chart is original numerical visualization and embeds no source photographs. Cambridge photographic montages remain private research artifacts.')
(D/'comparison-summary.json').write_text(json.dumps(result,indent=2)+'\n')
fig,axs=plt.subplots(1,2,figsize=(11,3.3),sharex=True)
for ax,group,title in zip(axs,[rows[:3],rows[3:]],['Known-join calibration','Proposed Aden-letter join']):
 y=np.arange(3);front=np.array([r['front_fraction'] for r in group])*100;back=np.array([r['reverse_fraction'] for r in group])*100
 ax.barh(y-.13,front,height=.25,color=['#126d74','#9fa7b1','#9fa7b1'],label='Fitted photograph');ax.barh(y+.13,back,height=.25,color=['#66a3a7','#c8cdd4','#c8cdd4'],label='Other photograph; same pose')
 ax.set_yticks(y,[r['label'] for r in group],fontsize=8);ax.invert_yaxis();ax.set_xlim(0,70);ax.set_xlabel('Selected boundary pixels in contact (%)',fontsize=8);ax.set_title(title,fontsize=11,loc='left');ax.spines[['top','right']].set_visible(False)
 for i,(f,b) in enumerate(zip(front,back)):ax.text(f+1,i-.13,f'{f:.1f}',va='center',fontsize=8);ax.text(b+1,i+.13,f'{b:.1f}',va='center',fontsize=8,color='#555')
handles,labels=axs[0].get_legend_handles_labels();fig.legend(handles,labels,loc='upper right',bbox_to_anchor=(.98,.93),frameon=False,ncol=2,fontsize=8)
fig.suptitle('Contour contact did not distinguish the proposed join from a comparison fragment',fontsize=12,x=.01,ha='left');fig.text(.01,.01,'Not recovery accuracy. Reverse-outline measurements are correlated; two comparisons do not estimate a false-positive rate.',fontsize=8,color='#555');fig.tight_layout(rect=(0,.07,1,.91));fig.savefig(D/'comparison-summary.svg');fig.savefig(D/'comparison-summary.png',dpi=160);plt.close(fig);print(json.dumps(result,indent=2))

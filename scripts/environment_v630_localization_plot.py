"""Figures for the empirical morphology test, preserving failed accuracy gate."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from environment_v630_localization import OUT,TARGET,SCALE

d=json.loads((OUT/'target-result.json').read_text())
records={r['plate']:r for r in d['records']}
candidates=[TARGET,*d['alternative_ids']]
event=['dnb03343','dnb03344','dnb03373']
labels=['1982-12-08 · first plate','1982-12-08 · second plate','1982-12-14']
fig,axes=plt.subplots(2,3,figsize=(13,8),layout='constrained')
for j,(plate,label) in enumerate(zip(event,labels)):
    r=records[plate];z=np.load(OUT/(plate+'-target-fit.npz'))
    ti=next(i for i,c in enumerate(d['catalog']) if c['source_id']==TARGET)
    origin=z['coords'][ti]
    extent=[(z['xx'].min()-.5-origin[0])*SCALE,(z['xx'].max()+.5-origin[0])*SCALE,
            (z['yy'].min()-.5-origin[1])*SCALE,(z['yy'].max()+.5-origin[1])*SCALE]
    ax=axes[0,j];a=z['data'];ax.imshow(a,origin='lower',cmap='gray_r',
        vmin=np.percentile(a,2),vmax=np.percentile(a,98),extent=extent)
    ax.set_title(label+'\n'+plate,fontsize=11)
    grid=r['profile_grid'];xs=sorted({x['dx_pixels'] for x in grid});ys=sorted({x['dy_pixels'] for x in grid})
    rss=np.array([[next(q['rss'] for q in grid if q['dx_pixels']==x and q['dy_pixels']==y) for x in xs] for y in ys])
    rel=100*(rss/r['best_profile']['rss']-1)
    profile_image=axes[1,j].imshow(rel,origin='lower',extent=[-31.68,31.68,-31.68,31.68],cmap='viridis',vmin=0,vmax=150)
    axes[1,j].set_title(f"Best component: {r['best_profile_distance_to_candidates_arcsec'][TARGET]:.2f} arcsec from V630",fontsize=10)
    for row in [0,1]:
        ax=axes[row,j]
        for k,s in enumerate(candidates[:4]):
            i=next(i for i,c in enumerate(d['catalog']) if c['source_id']==s)
            x,y=(z['coords'][i]-origin)*SCALE
            if k==0:ax.scatter([x],[y],marker='+',s=80,color='#ef533c',linewidths=1.5)
            else:ax.scatter([x],[y],marker='o',s=35,facecolors='none',edgecolors='#28a9e0',linewidths=1.5)
            ax.text(x+1,y+1,'V630' if k==0 else f'N{k}',color='#ef533c' if k==0 else '#28a9e0',fontsize=9)
        ax.set_xlim(-29,29);ax.set_ylim(-29,29);ax.set_xlabel('Relative image x (arcsec)')
        if j==0:ax.set_ylabel('Relative image y (arcsec)')
fig.suptitle('December plate morphology favors the V630 position\nIndependent reference stars set positions and empirical image shapes',fontsize=15,x=.02,ha='left')
fig.colorbar(profile_image,ax=axes[1,:],shrink=.8,pad=.02,label='RSS increase over best fit (%)')
fig.text(.02,-.035,'Top: original image pixels, independently scaled contrast. Bottom: residual increase over best position (0–150%, dark = lower).\nPhotographic contrast is not physical flux. The predefined 5-arcsec injection-accuracy gate failed; this is not confirmed source identification.',fontsize=10)
fig.savefig(OUT/'localization-field.png',dpi=180,bbox_inches='tight');plt.close(fig)

null=json.loads((OUT/'temporal-control-result.json').read_text())
inj=json.loads((OUT/'injection-refit-symmetric-result.json').read_text())
order=['dnb03315','dnb03329','dnb03343','dnb03344','dnb03373','dnb03400']
short=['Nov 8','Nov 16','Dec 8a','Dec 8b','Dec 14','Jan 8']
fig,axes=plt.subplots(1,3,figsize=(15,4.8),layout='constrained')
for i,plate in enumerate(order):
    values=[v['component_contrast'][TARGET] for v in records[plate]['variants']]
    p=values[0];axes[0].errorbar(i,p,yerr=[[p-min(values)],[max(values)-p]],fmt='o',
        capsize=4,color='#c44e34' if plate in event else '#246c87')
axes[0].set_xticks(range(6),short,rotation=35);axes[0].set_ylabel('Normalized photographic component contrast')
axes[0].set_title('Twelve model variants per plate',loc='left',fontsize=12)
axes[0].text(.02,.96,'Bars show model range, not error bars',transform=axes[0].transAxes,va='top',fontsize=9)
changes=[x['event_minus_quiet_contrast'] for x in null['rows']]
axes[1].hist(changes,bins=np.arange(-60,181,20),color='#246c87',alpha=.8)
axes[1].axvline(null['target_event_minus_quiet_contrast'],color='#c44e34',lw=2)
axes[1].text(155,4,'V630',rotation=90,color='#c44e34',va='bottom')
axes[1].set(xlabel='Event minus quiet contrast proxy',ylabel='Number of field controls')
axes[1].set_title('No equal change among 30 controls',loc='left',fontsize=12)
for s,label,color in [(TARGET,'Injected V630','#c44e34'),(d['alternative_ids'][0],'Injected nearest neighbor','#246c87')]:
    values=np.sort([r['error_arcsec'] for r in inj['rows'] if r['injected_source']==s])
    axes[2].step(values,np.arange(1,len(values)+1)/len(values),where='post',label=label,color=color)
axes[2].axvline(5,color='black',ls='--',lw=1);axes[2].axhline(.9,color='black',ls=':',lw=1)
axes[2].set(xlabel='Injection recovery error (arcsec)',ylabel='Cumulative fraction',xlim=(0,10),ylim=(0,1.02))
axes[2].set_title('Neighbor-refit accuracy gate failed',loc='left',fontsize=12,color='#a23d2c')
axes[2].legend(fontsize=9,loc='lower right',frameon=False)
for ax in axes:ax.grid(alpha=.15)
fig.suptitle('V630 candidate: stronger morphology, unresolved calibration limits',fontsize=15,x=.02,ha='left')
fig.text(.02,-.04,'Conditional injections omit the injected source and refit all other catalog amplitudes at each trial position. This is not blind identification.\nOnly 82.1% / 23.1% recover within 5 arcsec (required 90%). Additive density is approximate; no source or independent-telescope confirmation.',fontsize=10)
fig.savefig(OUT/'localization-validation.png',dpi=180,bbox_inches='tight');plt.close(fig)
print('Wrote two localization figures')

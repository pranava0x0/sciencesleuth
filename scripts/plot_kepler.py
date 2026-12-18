"""Render the published figures directly from the numerical analysis products."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Ellipse

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'docs';A=D/'assets'
r=json.loads((D/'data/kepler-analysis.json').read_text())
cut=json.loads((D/'data/kepler-cutouts.json').read_text())
boots=np.array(json.loads((D/'data/kepler-bootstrap.json').read_text())['joint'])
GREEN='#275441';INK='#202822';MUTED='#657168';RUST='#ac5838'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
                     'axes.spines.right':False,'axes.labelcolor':INK,'text.color':INK,
                     'axes.edgecolor':'#b7beb8','xtick.color':MUTED,'ytick.color':MUTED,
                     'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9','savefig.facecolor':'#fafbf9'})


def save(fig,name):
    fig.savefig(A/name,dpi=180,bbox_inches='tight',metadata={'Software':'Science Sleuth / Matplotlib'})
    plt.close(fig)


def mobile(fig,axes,name):
    fig.set_layout_engine(None)
    fig.set_size_inches(6,9)
    axes[0].set_position([.17,.59,.77,.32])
    axes[1].set_position([.17,.09,.77,.32])
    save(fig,name)


# Folded flux plus independent depths, never an artist's illustration.
fig,(ax,bx)=plt.subplots(1,2,figsize=(11,4.6),gridspec_kw={'width_ratios':[1.75,1]},layout='constrained')
t=np.concatenate([c['hours'] for c in cut]);y=np.concatenate([c['flattened_ppm'] for c in cut])
ax.scatter(t,y,s=5,color=GREEN,alpha=.14,rasterized=True)
centers=np.arange(-17.5,18,1.)
means=[];errs=[]
for center in centers:
    v=y[(t>=center-.5)&(t<center+.5)]
    means.append(np.mean(v));errs.append(np.std(v,ddof=1)/np.sqrt(len(v)))
ax.errorbar(centers,means,yerr=errs,fmt='o',color=GREEN,ms=4,capsize=2,lw=1)
ax.axhline(0,color=MUTED,lw=.8,alpha=.5)
ax.axvspan(-r['duration_hours']/2,r['duration_hours']/2,color=GREEN,alpha=.08)
ax.set(xlim=(-18,18),ylim=(-680,560),xlabel='Hours from predicted transit',ylabel='Relative flux (parts per million)')
ax.set_title('The dip after removing stellar variation',loc='left',fontsize=12,pad=15)
ax.text(.04,.08,f"{r['pdcsap_depth_ppm']:.0f} ppm · 0.028%",transform=ax.transAxes,fontsize=16,color=GREEN)
qs=r['quarters'];depth=[q['PDCSAP_FLUX']['depth_ppm'] for q in qs];errors=[q['PDCSAP_FLUX']['white_error_ppm'] for q in qs]
bx.axvline(0,color=MUTED,lw=.8);bx.axvline(r['pdcsap_depth_ppm'],color=GREEN,lw=1,alpha=.4)
bx.errorbar(depth,np.arange(len(qs)),xerr=errors,fmt='o',color=GREEN,capsize=3,ms=5)
bx.set(yticks=np.arange(len(qs)),yticklabels=[f"Q{q['quarter']}" for q in qs],xlabel='Dimming (ppm)',xlim=(-40,490))
bx.invert_yaxis();bx.set_title('Seven usable events',loc='left',fontsize=12,pad=15)
save(fig,'kepler-folded.png')
mobile(fig,[ax,bx],'kepler-folded-mobile.png')

# Each tiny detector stamp keeps its native orientation and signed difference.
for c in cut:
    ref=np.array(c['reference_image'],float);diff=np.array(c['difference_image'],float)
    fig,(ax,bx)=plt.subplots(1,2,figsize=(5.6,2.8),layout='constrained')
    im=ax.imshow(ref,origin='lower',cmap='Greys_r',interpolation='nearest')
    vmax=np.nanmax(abs(diff));im2=bx.imshow(diff,origin='lower',cmap='RdBu_r',norm=TwoSlopeNorm(0,-vmax,vmax),interpolation='nearest')
    for x in [ax,bx]:
        x.set_xticks([]);x.set_yticks([])
        x.plot(*c['reference_fit'][:2],marker='+',color='#69eac0',ms=13,mew=2)
    bx.plot(*c['difference_fit'][:2],marker='x',color='black',ms=7,mew=1.5)
    ax.set_title(f"Q{c['quarter']} · reference",fontsize=11,loc='left')
    bx.set_title('Missing light',fontsize=11,loc='left')
    cb=fig.colorbar(im2,ax=bx,shrink=.65,fraction=.05,pad=.04);cb.ax.tick_params(labelsize=8);cb.set_label('electrons / second',fontsize=8)
    save(fig,f"kepler-pixels-q{c['quarter']}.png")

# Star field and close-up use sky coordinates, after each quarter's rotation.
fig,(ax,bx)=plt.subplots(1,2,figsize=(11,5.0),layout='constrained')
for star in r['gaia_sources']:
    x,z=star['east_arcsec'],star['north_arcsec']
    if abs(x)<16 and abs(z)<16:
        ax.scatter(x,z,s=20+260*10**(-.15*(star['g_mag']-14.3)),color=GREEN,alpha=.7)
ax.plot(0,0,'+',color=INK,ms=16,mew=2)
ax.annotate('Target',(0,0),(2,-2.5),fontsize=11)
near=r['gaia_sources'][1]
ax.annotate(f"Nearest separate source\n{near['separation_arcsec']:.1f}″ · G {near['g_mag']:.1f}",
            (near['east_arcsec'],near['north_arcsec']),(5,-13),arrowprops={'arrowstyle':'-','color':MUTED},fontsize=10)
ax.add_patch(plt.Rectangle((-2,-2),4,4,fill=False,edgecolor=RUST,lw=1.3))
ax.set(xlim=(16,-16),ylim=(-16,16),xlabel='East offset (arcseconds)',ylabel='North offset (arcseconds)')
ax.set_aspect('equal');ax.set_title('Gaia stars around the target',loc='left',fontsize=12,pad=15)
bx.scatter(boots[:,0],boots[:,1],s=6,color=GREEN,alpha=.12)
for q in qs:
    x,z=q['offset_arcsec'];bx.scatter(x,z,s=25,facecolor='none',edgecolor=MUTED)
    bx.annotate(str(q['quarter']),(x,z),(4,4),textcoords='offset points',fontsize=8,color=MUTED)
pos=np.array(r['offset_east_north_arcsec']);vals,vecs=np.linalg.eigh(np.cov(boots.T));order=vals.argsort()[::-1];vals,vecs=vals[order],vecs[:,order]
angle=np.degrees(np.arctan2(vecs[1,0],vecs[0,0]))
bx.add_patch(Ellipse(pos,2*2.448*np.sqrt(vals[0]),2*2.448*np.sqrt(vals[1]),angle=angle,fill=False,color=GREEN,lw=1))
bx.scatter(*pos,marker='D',color=GREEN,s=55,zorder=5,label='Combined fit')
bx.plot(0,0,'+',color=INK,ms=16,mew=2,label='Reference star')
bx.annotate(f"{r['offset_radius_arcsec']:.2f}″",pos,(-.8,-.5),arrowprops={'arrowstyle':'-','color':GREEN},color=GREEN,fontsize=15)
bx.set(xlim=(2,-2),ylim=(-2,2),xlabel='East offset (arcseconds)',ylabel='North offset (arcseconds)')
bx.set_aspect('equal');bx.legend(loc='lower left',fontsize=9,frameon=False);bx.set_title('Dimming source, enlarged',loc='left',fontsize=12,pad=15)
save(fig,'kepler-source.png')
mobile(fig,[ax,bx],'kepler-source-mobile.png')

# Show the stellar background that invalidated the initial straight-line baseline.
fig,axs=plt.subplots(4,2,figsize=(11,11),layout='constrained',sharex=True)
for ax,c in zip(axs.flat,cut):
    tt=np.array(c['hours']);ax.plot(tt,c['pdcsap_ppm'],'.',ms=3,color=GREEN)
    ax.plot(tt,c['baseline_ppm'],color=RUST,lw=1.4)
    ax.axvspan(-r['duration_hours']/2,r['duration_hours']/2,color=GREEN,alpha=.1)
    ax.set_title(f"Q{c['quarter']}",loc='left',fontsize=11)
    ax.set(xlabel='Hours from predicted transit',ylabel='Flux (ppm)',xlim=(-24,24))
axs.flat[-1].axis('off');axs.flat[-1].text(0,.75,'Green: measured PDCSAP flux\nRust: fitted stellar baseline\nShade: predicted transit',fontsize=12,linespacing=1.8)
save(fig,'kepler-local-lightcurves.png')

# Baseline sensitivity and shifted-phase controls are diagnostics, not a FAP.
fig,(ax,bx)=plt.subplots(1,2,figsize=(10,4.3),layout='constrained')
ctrl=r['phase_controls'];ax.scatter([c['shift_days'] for c in ctrl],[c['depth_ppm'] for c in ctrl],color=MUTED,s=25)
ax.scatter(0,r['pdcsap_depth_ppm'],color=GREEN,s=65);ax.axhline(0,color=MUTED,lw=.7)
ax.set(xlabel='Shift from predicted time (days)',ylabel='Fitted dimming (ppm)',title='The dip is tied to the predicted times')
sens=r['sensitivity'];bx.scatter([s['half_window_days'] for s in sens],[s['depth_ppm'] for s in sens],color=GREEN,s=45)
for s in sens:bx.annotate(f"degree {s['degree']}",(s['half_window_days'],s['depth_ppm']),(5,5),textcoords='offset points',fontsize=8)
bx.set(xlabel='Baseline half-width (days)',ylabel='Fitted dimming (ppm)',ylim=(200,410),xlim=(.4,2.45),title='Depth depends modestly on baseline')
save(fig,'kepler-checks.png')
mobile(fig,[ax,bx],'kepler-checks-mobile.png')
print('14 Kepler figures exported')

"""Package the authorized public same-cadence cross-check and bounded TESS test."""
import json
import shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from environment_kbonus_depth import ROOT,RAW,D,load,windows,evaluate

def bins(ws,amplitude):
    x=[];y=[];e=[]
    for w in ws:
        box=(abs(w['t'])<=D/2).astype(float)
        beta=np.linalg.lstsq(w['poly']/w['e'][:,None],(w['y']+amplitude*box)/w['e'],rcond=None)[0]
        baseline=w['poly']@beta
        x.extend(w['t']*24);y.extend((w['y']-baseline)/baseline*1e6);e.extend(w['e']/baseline*1e6)
    x=np.asarray(x);y=np.asarray(y);e=np.asarray(e);result=[]
    for lo in np.arange(-12,12,1.):
        m=(x>=lo)&(x<lo+1)
        if not m.any():continue
        wt=1/e[m]**2
        result.append(dict(hour=float(lo+.5),relative_flux_ppm=float(np.sum(wt*y[m])/wt.sum()),
                           error_ppm=float(np.sqrt(1/wt.sum())),cadences=int(m.sum())))
    return result

def main():
    d=json.loads((RAW/'kbonus-depth-result.json').read_text());qs,_=load()
    fig,axs=plt.subplots(2,1,figsize=(9,7),gridspec_kw={'height_ratios':[1.3,1]})
    folded={};colors={'kbonus_psf':'#18667a','spoc_pdcsap':'#b06932'}
    labels={'kbonus_psf':'KBONUS PSF extraction','spoc_pdcsap':'SPOC PDCSAP'}
    for index,series in enumerate(colors):
        ws=windows(qs,series);r=evaluate(ws,shape='box');f=bins(ws,r['depth_ppm']/1e6);folded[series]=f
        axs[0].errorbar([v['hour']+(.09 if index else -.09) for v in f],[v['relative_flux_ppm'] for v in f],
                        yerr=[v['error_ppm'] for v in f],fmt='o',ms=3.5,color=colors[series],label=labels[series],capsize=2,alpha=.85)
        row=next(z for z in d['measurements'] if z['series']==series and z['shape']=='box')
        rs=row['per_event'];axs[1].errorbar(np.arange(len(rs))+(.08 if index else -.08),[z['depth_ppm'] for z in rs],
                        yerr=[z['error_ppm'] for z in rs],fmt='o',ms=4,color=colors[series],capsize=2)
    axs[0].axvspan(-D*12,D*12,color='#bbc7bc',alpha=.2)
    axs[0].axhline(0,color='gray',lw=.6);axs[0].legend(frameon=False,fontsize=9)
    axs[0].set(xlabel='Hours from published transit center',ylabel='Relative flux (ppm)',xlim=(-12,12))
    axs[1].set(xticks=np.arange(len(rs)),xticklabels=['Q'+str(z['quarter']) for z in rs],ylabel='Fitted box depth (ppm)',xlabel='Same seven events')
    axs[1].axhline(0,color='gray',lw=.6)
    for ax in axs:ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.12)
    fig.suptitle('A separate Kepler extraction reproduces the shallow dip',x=.09,ha='left',fontsize=14)
    fig.text(.09,.91,'251 ±27 ppm in KBONUS; 268 ±27 ppm in SPOC on 648 identical good cadences.',fontsize=10)
    fig.text(.09,.025,'Same telescope exposures, different extraction methods—not independent detections.\nCubic local baselines; fixed ephemeris and box duration. Statistical errors exclude baseline/systematic uncertainty.',fontsize=8.5)
    fig.tight_layout(rect=[.02,.08,.99,.90]);fig.savefig(ROOT/'docs/assets/kepler-kbonus-common.png',dpi=180);plt.close(fig)
    manifest=json.loads((RAW/'manifest.json').read_text())
    public={k:d[k] for k in ['target','measurements','exact_cadence_checks','bounded_timing_profile','fixed_shape_sensitivities','catalog_shape_injections','neighbor_checks','caution']}
    public.update(classification='Independent extraction of the same exposures',folded_bins=folded,
                  source_records=manifest['records'],documentation=['https://archive.stsci.edu/hlsp/kbonus-bkg','https://arxiv.org/abs/2310.17733'],
                  reproduce=['python3 scripts/environment_tess_fetch.py','.venv-kepler/bin/python scripts/environment_kbonus_depth.py','.venv-kepler/bin/python scripts/environment_kbonus_publish.py'],
                  plot='assets/kepler-kbonus-common.png')
    (ROOT/'docs/data/kepler-kbonus.json').write_text(json.dumps(public,indent=2)+'\n')
    tess=json.loads((RAW/'result.json').read_text());tess.update(plot='assets/tess-k07833-precision.png',
        reproduce=['python3 scripts/environment_tess_fetch.py','.venv-kepler/bin/python scripts/environment_tess_k07833.py'])
    (ROOT/'docs/data/kepler-tess-check.json').write_text(json.dumps(tess,indent=2)+'\n')
    shutil.copyfile(RAW/'tess-precision.png',ROOT/'docs/assets/tess-k07833-precision.png')
    # Mobile figure keeps labels readable without changing data or limits.
    fig,axs=plt.subplots(2,1,figsize=(5,5.6),gridspec_kw={'height_ratios':[1.3,1]})
    for index,series in enumerate(colors):
        f=folded[series]
        axs[0].errorbar([v['hour']+(.09 if index else -.09) for v in f],
                        [v['relative_flux_ppm'] for v in f],yerr=[v['error_ppm'] for v in f],
                        fmt='o',ms=3,color=colors[series],label=['KBONUS','SPOC'][index],capsize=1)
        row=next(z for z in d['measurements'] if z['series']==series and z['shape']=='box')
        rs=row['per_event']
        axs[1].errorbar(np.arange(len(rs))+(.08 if index else -.08),[z['depth_ppm'] for z in rs],
                        yerr=[z['error_ppm'] for z in rs],fmt='o',ms=3,color=colors[series],capsize=2)
    axs[0].axvspan(-D*12,D*12,color='#bbc7bc',alpha=.2)
    axs[0].legend(frameon=False,ncol=2,fontsize=10,loc='lower center')
    axs[0].set(xlabel='Hours from transit center',ylabel='Relative flux (ppm)',xlim=(-12,12),ylim=(-450,220))
    axs[1].set(xticks=np.arange(len(rs)),xticklabels=['Q'+str(z['quarter']) for z in rs],ylabel='Transit depth (ppm)',xlabel='Kepler observing quarter')
    for ax in axs:
        ax.axhline(0,color='gray',lw=.6);ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y',alpha=.12);ax.tick_params(labelsize=10)
    fig.tight_layout(pad=1.0);fig.savefig(ROOT/'docs/assets/kepler-kbonus-mobile.png',dpi=180);plt.close(fig)
    print('Published compact data and plots; no HTML edits')

if __name__=='__main__':main()

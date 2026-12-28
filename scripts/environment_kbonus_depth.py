"""Same-exposure KBONUS/SPOC cross-check and bounded transit-shape sensitivity."""
import json
from pathlib import Path
import numpy as np
import batman
from astropy.io import fits
from scipy.optimize import minimize

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/tess-k07833'
K=json.loads((RAW/'koi-cumulative.json').read_text())[0]
P=K['koi_period'];E=K['koi_time0bk'];D=K['koi_duration']/24

def physical(t,stretch=1):
    p=batman.TransitParams();p.t0=0;p.per=P;p.rp=K['koi_ror'];p.a=K['koi_dor'];p.inc=K['koi_incl'];p.ecc=0;p.w=90
    p.u=[K['koi_ldm_coeff1'],K['koi_ldm_coeff2']];p.limb_dark='quadratic'
    peak=1-batman.TransitModel(p,np.array([0.])).light_curve(p)[0]
    flux=batman.TransitModel(p,np.ascontiguousarray(t/stretch),supersample_factor=15,exp_time=1765.464/86400/stretch).light_curve(p)
    return (1-flux)/peak,peak

def load():
    original={}
    for path in (ROOT/'data/raw/kepler').glob('*llc.fits'):
        with fits.open(path) as h:original[int(h[0].header['QUARTER'])]=h[1].data.copy()
    quarters=[];checks=[]
    with fits.open(RAW/'kbonus-kic7300182.fits') as hs:
        assert hs[0].header['KEPLERID']==7300182
        assert hs[0].header['GAIAID']=='Gaia DR3 2077210462561453952'
        for h in hs:
            if not h.name.startswith('LIGHTCURVE_Q'):continue
            q=int(h.header['QUARTER']);a=h.data;b=original[q]
            ids,ia,ib=np.intersect1d(a['CADENCENO'],b['CADENCENO'],return_indices=True)
            valid=(a['SAP_QUALITY'][ia]==0)&(b['SAP_QUALITY'][ib]==0)
            ia=ia[valid];ib=ib[valid]
            delta=float(np.nanmax(abs(a['TIME'][ia]-b['TIME'][ib])))
            assert delta<1e-4
            series={'kbonus_psf':(a['FLUX'][ia],a['FLUX_ERR'][ia]),
                    'kbonus_mean_psf':(a['PSF_FLUX_NOVA'][ia],a['PSF_FLUX_ERR_NOVA'][ia]),
                    'kbonus_sap':(a['SAP_FLUX'][ia],a['SAP_FLUX_ERR'][ia]),
                    'spoc_pdcsap':(b['PDCSAP_FLUX'][ib],b['PDCSAP_FLUX_ERR'][ib]),
                    'spoc_sap':(b['SAP_FLUX'][ib],b['SAP_FLUX_ERR'][ib])}
            # Exact common finite positive-error mask prevents pipeline-specific cadence selection.
            common=np.isfinite(a['TIME'][ia])
            for y,e in series.values():common &= np.isfinite(y)&np.isfinite(e)&(e>0)
            quarters.append(dict(quarter=q,time=a['TIME'][ia][common],
                                 series={k:(v[0][common],v[1][common]) for k,v in series.items()}))
            checks.append(dict(quarter=q,quality_zero_common=int(valid.sum()),finite_all_series=int(common.sum()),maximum_time_difference_days=delta,
                               psf_fraction=float(h.header['PSFFRAC']),perturbation_ratio=float(h.header['PERTRATI'])))
    return quarters,checks

def windows(quarters,series,window=1,degree=3):
    out=[]
    for q in quarters:
        for n in range(8):
            center=E+n*P;sel=abs(q['time']-center)<=window;t=q['time'][sel]-center
            if (abs(t)<=D/2).sum()<8 or (t< -max(.25,D)).sum()<8 or (t>max(.25,D)).sum()<8:continue
            y,e=(x[sel] for x in q['series'][series]);scale=np.median(y);y=y/scale;e=e/scale
            poly=np.column_stack([t**k for k in range(degree+1)]);a=poly/e[:,None];Q=np.linalg.qr(a,mode='reduced')[0]
            yy=y/e;yr=yy-Q@(Q.T@yy)
            out.append(dict(quarter=q['quarter'],cycle=n,t=t,y=y,e=e,Q=Q,yr=yr,poly=poly))
    return out

def evaluate(ws,offset=(0,0),stretch=1,shape='physical'):
    terms=[]
    for w in ws:
        t=w['t']-offset[0]-w['cycle']*offset[1]
        template=(abs(t)<=D*stretch/2).astype(float) if shape=='box' else physical(t,stretch)[0]
        a=-template/w['e'];ar=a-w['Q']@(w['Q'].T@a)
        terms.append((ar,w['yr']))
    aa=sum(a@a for a,y in terms);ay=sum(a@y for a,y in terms);yy=sum(y@y for a,y in terms)
    amp=ay/aa;chi=yy-ay*ay/aa;count=sum(len(w['t']) for w in ws)
    scale=max(1,chi/(count-4*len(ws)-1))
    return dict(depth_ppm=float(amp*1e6),error_ppm=float(np.sqrt(scale/aa)*1e6),chi2=float(chi),cadences=count,events=len(ws))

def neighbor_checks():
    results=[]
    for path in RAW.glob('kbonus-207*.fits'):
        qs=[];fractions={}
        with fits.open(path) as hs:
            ident=hs[0].header['GAIAID']
            for h in hs:
                if not h.name.startswith('LIGHTCURVE_Q'):continue
                d=h.data;g=(d['SAP_QUALITY']==0)&np.isfinite(d['TIME'])&np.isfinite(d['FLUX'])&(d['FLUX_ERR']>0)
                q=int(h.header['QUARTER']);fractions[q]=float(h.header['PSFFRAC'])
                qs.append(dict(quarter=q,time=d['TIME'][g],series={'psf':(d['FLUX'][g],d['FLUX_ERR'][g])}))
        ws=windows(qs,'psf')
        results.append(dict(id=ident,available_event_quarters=[w['quarter'] for w in ws],
                            event_psf_fractions=[fractions[w['quarter']] for w in ws],
                            estimate=evaluate(ws,shape='box') if ws else None,
                            status='Insufficient reliable coverage; do not use as an additional neighbor exclusion.'))
    return results

def main():
    quarters,checks=load();measurements=[]
    for series in quarters[0]['series']:
        ws=windows(quarters,series)
        for shape in ['box','physical']:
            result=evaluate(ws,shape=shape)
            result.update(series=series,shape=shape,per_event=[dict(quarter=w['quarter'],cycle=w['cycle'],**evaluate([w],shape=shape)) for w in ws])
            measurements.append(result)
    ws=windows(quarters,'kbonus_psf')
    grid=[]
    for epoch in np.linspace(-.15,.15,31):
        for period in np.linspace(-.015,.015,31):
            r=evaluate(ws,(epoch,period));grid.append(dict(epoch_offset=float(epoch),period_offset=float(period),**r))
    best=min(grid,key=lambda x:x['chi2'])
    fit=minimize(lambda p:evaluate(ws,p)['chi2'],[best['epoch_offset'],best['period_offset']],bounds=[(-.15,.15),(-.015,.015)],method='Nelder-Mead',options={'xatol':1e-7,'fatol':1e-6})
    best_fit=dict(epoch_offset_days=float(fit.x[0]),period_offset_days=float(fit.x[1]),**evaluate(ws,fit.x))
    sensitivities=[]
    for window in [.6,1.,1.5]:
        for stretch in [.8,1.,1.2]:
            ww=windows(quarters,'kbonus_psf',window)
            sensitivities.append(dict(window_days=window,duration_scale=stretch,fixed_ephemeris=evaluate(ww,stretch=stretch),profiled_ephemeris=evaluate(ww,fit.x,stretch=stretch)))
    # Noiseless published-shape injection isolates the box-versus-physical estimator difference.
    injections=[]
    for w in ws:
        template,peak=physical(w['t']);yy=(1-template*peak)/w['e'];yr=yy-w['Q']@(w['Q'].T@yy)
        injections.append(dict(quarter=w['quarter'],input_peak_ppm=peak*1e6,box_recovered=evaluate([{**w,'yr':yr}],shape='box')['depth_ppm']))
    result=dict(target='K07833.01',measurements=measurements,exact_cadence_checks=checks,bounded_timing_profile=best_fit,
                fixed_shape_sensitivities=sensitivities,catalog_shape_injections=injections,profile_grid=grid,
                neighbor_checks=neighbor_checks(),
                caution='Same telescope exposures and correlated noise. Profiled estimates are sensitivity checks, not new independent detections or a validated ephemeris. No catalog-error or planet-radius claim.')
    (RAW/'kbonus-depth-result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'measurements':[{k:v for k,v in r.items() if k!='per_event'} for r in measurements],'profile':best_fit,'sensitivities':sensitivities},indent=2))

if __name__=='__main__':main()

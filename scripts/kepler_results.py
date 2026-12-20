"""Uncertainty, controls, and publication data for the K07833.01 investigation."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from kepler_pixels import (ROOT, RAW, PERIOD, EPOCH, DURATION, load_events, analyze,
                           regression, matrix, joint_source, offset)

OUT=ROOT/'docs/data'
OUT.mkdir(exist_ok=True)


def summarize_depth(rows, field='PDCSAP_FLUX'):
    depths=np.array([r[field]['depth_ppm'] for r in rows])
    errors=np.array([r[field]['white_error_ppm'] for r in rows])
    weights=1/errors**2
    return float(np.average(depths,weights=weights)),float(1/np.sqrt(weights.sum()))


def flux_control(event, shift):
    lc=event['lc'];dt=lc['TIME']-event['center']-shift
    select=event['good']&(abs(dt)<1.)&np.isfinite(lc['PDCSAP_FLUX'])
    t=dt[select]
    if (abs(t)<DURATION/2).sum()<8 or (t<-.25).sum()<8 or (t>.25).sum()<8:
        return None
    b,e,_=regression(t,lc['PDCSAP_FLUX'][select],lc['PDCSAP_FLUX_ERR'][select])
    return {'PDCSAP_FLUX':{'depth_ppm':float(b[-1,0]/b[0,0]*1e6),'white_error_ppm':float(e[0]/b[0,0]*1e6)}}


def difference_weights(a):
    x=matrix(a['dt']);errors=a['pixelerr'].reshape(len(x),-1)
    w=np.zeros_like(errors,dtype=float)
    for i,ee in enumerate(errors.T):
        good=np.isfinite(ee)&(ee>0)
        if good.sum()<10:continue
        inv=np.linalg.inv((x[good]/ee[good,None]).T@(x[good]/ee[good,None]))
        w[good,i]=(inv[-1]@x[good].T)/ee[good]**2
    return w


def main():
    all_events=load_events()
    events=[e for e in all_events if e['quarter']!=5]
    results=[analyze(e) for e in events]
    rows=[r[0] for r in results];arrays=[r[1] for r in results]
    location,chi,onstar,amps=joint_source(events,arrays)
    for e,r,a in zip(events,rows,arrays):
        lc=e['lc'];sel=a['selected'];dt=a['dt']
        beta,err,res=regression(dt,lc['PDCSAP_FLUX'][sel],lc['PDCSAP_FLUX_ERR'][sel])
        baseline=matrix(dt)[:,:-1]@beta[:-1,0]
        a['flat_ppm']=(lc['PDCSAP_FLUX'][sel]-baseline)/beta[0,0]*1e6
        a['pdc_ppm']=(lc['PDCSAP_FLUX'][sel]/beta[0,0]-1)*1e6
        a['baseline_ppm']=(baseline/beta[0,0]-1)*1e6
        a['pdc_error_ppm']=lc['PDCSAP_FLUX_ERR'][sel]/beta[0,0]*1e6
    sensitivity=[]
    for window,degree in [(.6,2),(1.,2),(1.,3),(1.5,3),(2.,4)]:
        rs=[analyze(e,window,degree) for e in events]
        pos,c0,c1,_=joint_source(events,[r[1] for r in rs])
        sensitivity.append(dict(half_window_days=window,degree=degree,
                                depth_ppm=summarize_depth([r[0] for r in rs])[0],
                                offset_arcsec=pos.tolist()))
    leave_one_out=[]
    for i,e in enumerate(events):
        pos,*_=joint_source(events[:i]+events[i+1:],arrays[:i]+arrays[i+1:])
        leave_one_out.append(dict(omitted_quarter=e['quarter'],offset_arcsec=pos.tolist(),
                                  depth_ppm=summarize_depth(rows[:i]+rows[i+1:])[0]))
    controls=[]
    for shift in np.r_[-np.arange(2,6.01,.25),np.arange(2,6.01,.25)]:
        cs=[flux_control(e,float(shift)) for e in events]
        if all(r is not None for r in cs):
            controls.append(dict(shift_days=float(shift),depth_ppm=summarize_depth(cs)[0]))
    print('Depth',summarize_depth(rows),'SAP',summarize_depth(rows,'SAP_FLUX'),flush=True)
    print('Location',location,'chi2',chi,'on-star',onstar,'controls',len(controls),flush=True)
    # Circular moving-block bootstrap of cadence residuals, preserving covariance
    # between all pixels. Five long cadences is ~2.45 hours. Conditional on baseline.
    rng=np.random.default_rng(783301);weights=[difference_weights(a) for a in arrays]
    bootstrap=[];per_quarter=[[] for _ in events]
    for iteration in range(300):
        images=[]
        for i,(e,a,w) in enumerate(zip(events,arrays,weights)):
            n=len(a['dt']);starts=rng.integers(0,n,size=int(np.ceil(n/5)))
            ids=((starts[:,None]+np.arange(5))%n).ravel()[:n]
            delta=np.sum(w*np.nan_to_num(a['residual'][ids]),axis=0).reshape(a['diff'].shape)
            im=a['diff']+delta;images.append(im)
            dp,_,_=e['prf'].fit(im,a['differr'],a['fit'][:2])
            per_quarter[i].append(offset(e['wcs'],dp,a['ref_fit']).tolist())
        pos,*_=joint_source(events,arrays,images)
        bootstrap.append(pos.tolist())
        if (iteration+1)%100==0:print('Bootstrap',iteration+1,flush=True)
    boots=np.array(bootstrap)
    # Noiseless injected images validate sky-coordinate mapping and PRF fitting.
    injection=[]
    for injected in [[0.,0.],[-2.,1.],[1.,-3.]]:
        ims=[]
        for e,a,amp in zip(events,arrays,amps):
            ref=a['ref_fit'][:2]
            jac=np.column_stack([offset(e['wcs'],ref+[1,0],ref),offset(e['wcs'],ref+[0,1],ref)])
            pos=ref+np.linalg.solve(jac,injected)
            ims.append(amp*e['prf'].image(*pos))
        recovered,*_=joint_source(events,arrays,ims)
        injection.append(dict(injected_arcsec=injected,recovered_arcsec=recovered.tolist()))
    stars=list(csv.DictReader((RAW/'gaia.csv').open()))
    host=next(s for s in stars if s['source_id']=='2077210462561453952')
    field=[]
    for s in stars:
        # Propagate Gaia J2016.0 to approximate mission midpoint J2011.5.
        east=(float(s['ra'])-float(host['ra']))*np.cos(np.radians(float(host['dec'])))*3600
        north=(float(s['dec'])-float(host['dec']))*3600
        east+=(float(s['pmra'] or 0)-float(host['pmra']))*(-4.5)/1000
        north+=(float(s['pmdec'] or 0)-float(host['pmdec']))*(-4.5)/1000
        field.append(dict(source_id=s['source_id'],g_mag=float(s['phot_g_mean_mag']),
                          east_arcsec=east,north_arcsec=north,separation_arcsec=float(np.hypot(east,north))))
    field.sort(key=lambda s:s['separation_arcsec'])
    neighbor_fits=[]
    for s in field[1:4]:
        score,amplitudes=joint_source(events,arrays,fixed_offset=[s['east_arcsec'],s['north_arcsec']])
        neighbor_fits.append(dict(source_id=s['source_id'],separation_arcsec=s['separation_arcsec'],
                                  chi2=score,delta_chi2_from_best=score-chi,
                                  note='Fixed Gaia-relative position; quarterly amplitudes and backgrounds remain free. Statistical model comparison only.'))
    manifest=[]
    for p in sorted(RAW.glob('*.fits*')):
        kind='lightcurves' if 'llc' in p.name else 'target_pixel_files'
        url=('https://archive.stsci.edu/missions/kepler/fpc/prf/' if '_prf.' in p.name
             else f'https://archive.stsci.edu/pub/kepler/{kind}/0073/007300182/')+p.name
        manifest.append(dict(file=p.name,url=url,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    result=dict(target='K07833.01 / KIC 7300182',date='2026-12-18',period_days=PERIOD,
                epoch_bkjd=EPOCH,duration_hours=DURATION*24,quality='both flags exactly zero',
                excluded=[dict(quarter=5,reason='No adequate post-event baseline within ±1 day; gap begins just after transit.')],
                pdcsap_depth_ppm=summarize_depth(rows)[0],pdcsap_white_error_ppm=summarize_depth(rows)[1],
                sap_depth_ppm=summarize_depth(rows,'SAP_FLUX')[0],
                offset_east_north_arcsec=location.tolist(),offset_radius_arcsec=float(np.linalg.norm(location)),
                bootstrap_std_arcsec=boots.std(axis=0,ddof=1).tolist(),
                bootstrap_coordinate_percentiles={str(p):np.percentile(boots,p,axis=0).tolist() for p in [2.5,16,50,84,97.5]},
                # Delete-one-quarter jackknife: unlike the within-window bootstrap it also
                # reflects quarter-to-quarter differences in detector position and PRF.
                jackknife_std_arcsec=(np.sqrt((len(leave_one_out)-1)/len(leave_one_out)*np.sum(
                    (np.array([r['offset_arcsec'] for r in leave_one_out])
                     -np.mean([r['offset_arcsec'] for r in leave_one_out],axis=0))**2,axis=0))).tolist(),
                bootstrap_note='300 circular residual block resamples, 5 cadences per block; conditional on the polynomial and PRF models. Does not include calibration systematics.',
                delta_chi2_onstar=float(onstar-chi),quarters=rows,sensitivity=sensitivity,
                leave_one_out=leave_one_out,phase_controls=controls,
                control_std_ppm=float(np.std([c['depth_ppm'] for c in controls],ddof=1)),
                gaia_sources=field,neighbor_fits=neighbor_fits,injection_checks=injection,files=manifest)
    (OUT/'kepler-analysis.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    (OUT/'kepler-bootstrap.json').write_text(json.dumps(dict(joint=bootstrap,quarter=per_quarter),separators=(',',':'))+'\n')
    # Small numerical source for independent plotting; raw FITS remain at MAST.
    pub=[]
    for e,a in zip(events,arrays):
        pub.append(dict(quarter=e['quarter'],hours=(a['dt']*24).tolist(),
                        flattened_ppm=a['flat_ppm'].tolist(),pdcsap_ppm=a['pdc_ppm'].tolist(),
                        baseline_ppm=a['baseline_ppm'].tolist(),flux_error_ppm=a['pdc_error_ppm'].tolist(),
                        reference_image=a['ref'].tolist(),difference_image=a['diff'].tolist(),
                        difference_error=a['differr'].tolist(),reference_fit=a['ref_fit'].tolist(),
                        difference_fit=a['fit'].tolist()))
    # Missing, uncollected pixels serialize as null, never nonstandard NaN.
    def clean(v):
        if isinstance(v,float) and not np.isfinite(v):return None
        if isinstance(v,list):return [clean(x) for x in v]
        if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
        return v
    (OUT/'kepler-cutouts.json').write_text(json.dumps(clean(pub),separators=(',',':'),allow_nan=False)+'\n')
    print(json.dumps({k:result[k] for k in ['pdcsap_depth_ppm','pdcsap_white_error_ppm','offset_east_north_arcsec','bootstrap_std_arcsec','control_std_ppm']},indent=2))


if __name__=='__main__':main()

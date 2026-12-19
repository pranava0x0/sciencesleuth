"""Empirical photographic morphology only; no calibrated flux or Gaussian significance.

Reference and target stages are separate. Frozen plans under .private/v630-*.md.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
import pandas as pd
from astropy.io import fits
from astropy.wcs import WCS
from scipy.ndimage import map_coordinates, gaussian_filter
from scipy.optimize import least_squares, nnls

ROOT=Path(__file__).resolve().parents[1]
INPUT=ROOT/'rawdata/raw/new/stellar-depth'
OUT=ROOT/'rawdata/raw/new/stellar-localization'
OUT.mkdir(parents=True,exist_ok=True)
TARGET='1944248097659113088'
SCALE=1.44
REG=json.loads((INPUT/'registration-result.json').read_text())
CAT=pd.read_csv(INPUT/'gaia-dr3-wide-psf.csv',dtype={'source_id':str})
W=WCS(fits.getheader(ROOT/'data/raw/new/v630-dnb03343.fits.gz'))
years=1982.94-2016
CAT['ra1982']=CAT.ra+CAT.pmra.fillna(0)*years/3.6e6/np.cos(np.deg2rad(CAT.dec))
CAT['dec1982']=CAT.dec+CAT.pmdec.fillna(0)*years/3.6e6
CAT['x'],CAT['y']=W.world_to_pixel_values(CAT.ra1982,CAT.dec1982)
REFIDS=set(json.loads((INPUT/'reference-feasibility.json').read_text())['dominant_reference_ids'])


def stamp(a,center,radius=20):
    yy,xx=np.mgrid[-radius:radius+1,-radius:radius+1]
    return map_coordinates(a,[yy+center[1],xx+center[0]],order=1,mode='constant',cval=np.nan)


def reference_fit(a,prediction,ceiling):
    z=stamp(a,prediction,15)
    yy,xx=np.mgrid[-15:16,-15:16]
    ann=(xx*xx+yy*yy)>=12**2
    bg=float(np.median(z[ann]));mad=float(np.median(np.abs(z[ann]-bg)))
    core=xx*xx+yy*yy<=6**2
    peak=float(np.max(z[core]));amp=peak-bg
    if peak>=ceiling:return dict(accepted=False,reason='peak_above_99.9_percentile',peak=peak)
    if amp<5*mad:return dict(accepted=False,reason='contrast_below_5_MAD',contrast=amp,MAD=mad)
    def model(p):
        amplitude,cx,cy,sx,sy,rho,b0,bx,by=p
        u=(xx-cx)/sx;v=(yy-cy)/sy
        return amplitude*np.exp(-(u*u+v*v-2*rho*u*v)/(2*(1-rho*rho)))+b0+bx*xx+by*yy
    start=[amp,0,0,6,6,0,bg,0,0]
    lower=[0,-6,-6,2,2,-.7,-np.inf,-np.inf,-np.inf]
    upper=[np.inf,6,6,12,12,.7,np.inf,np.inf,np.inf]
    fit=least_squares(lambda p:(model(p)-z).ravel()/max(mad,1),start,bounds=(lower,upper),loss='soft_l1',max_nfev=200)
    p=fit.x;center=prediction+p[1:3]
    if np.linalg.norm(p[1:3])>6:return dict(accepted=False,reason='centroid_displacement_over_6_pixels')
    plateau=int(np.sum((z>=bg+.98*amp)&(xx*xx+yy*yy<=8**2)))
    if plateau>20:return dict(accepted=False,reason='flat_top',plateau_pixels=plateau)
    patch=stamp(a,center,20);gy,gx=np.mgrid[-20:21,-20:21]
    background=p[6]+p[7]*(gx+p[1])+p[8]*(gy+p[2])
    patch=patch-background
    norm=float(np.maximum(patch,0)[gx*gx+gy*gy<=12**2].sum())
    return dict(accepted=True,center=center.tolist(),diagnostic_sigma_xy=p[3:5].tolist(),
        diagnostic_rho=float(p[5]),contrast=amp,background=bg,MAD=mad,plateau_pixels=plateau,
        normalized_stamp=patch/norm,norm=norm,
        diagnostic_fit_rms=float(np.sqrt(np.mean((model(p)-z)**2))))


def make_template(stamps):
    p=np.median(np.stack(stamps),axis=0)
    y,x=np.mgrid[-20:21,-20:21]
    p-=np.median(p[x*x+y*y>=17**2])
    p=np.maximum(p,0)
    p/=p[x*x+y*y<=12**2].sum()
    return p


def references():
    reports=[]
    for rec in REG['records']:
        a=fits.getdata(ROOT/rec['input_file']).astype(float)
        ceiling=float(np.percentile(a,99.9))
        rows=[];stamps={}
        for _,star in CAT[CAT.source_id.isin(REFIDS)].sort_values('source_id').iterrows():
            pred=np.array([star.x,star.y])+rec['validation_median_offset_xy']
            entry=dict(source_id=star.source_id,G=float(star.phot_g_mean_mag),
                       missing_proper_motion=bool(pd.isna(star.pmra) or pd.isna(star.pmdec)),
                       base_xy=[star.x,star.y],predicted_xy=pred.tolist())
            if pred.min()<45 or pred.max()>a.shape[0]-45:
                entry.update(accepted=False,reason='stamp_outside_edge_margin')
            else:
                f=reference_fit(a,pred,ceiling)
                if f['accepted']:stamps[star.source_id]=f.pop('normalized_stamp')
                entry.update(f)
            rows.append(entry)
        accepted=[r for r in rows if r['accepted']]
        for i,r in enumerate(accepted):r['group']='held_out' if i%3==0 else 'fit'
        fitrows=[r for r in accepted if r['group']=='fit'];hold=[r for r in accepted if r['group']=='held_out']
        out=dict(plate=rec['plate'],input_file=rec['input_file'],input_sha256=rec['sha256'],
                 image_99_9_percentile=ceiling,reference_rows=rows,fit_count=len(fitrows),held_out_count=len(hold))
        out['reference_gate_passed']=len(fitrows)>=6 and len(hold)>=4
        if out['reference_gate_passed']:
            x=np.array([r['base_xy']+[1] for r in fitrows]);y=np.array([r['center'] for r in fitrows])
            keep=np.ones(len(x),dtype=bool)
            for _ in range(3):
                affine=np.linalg.lstsq(x[keep],y[keep],rcond=None)[0]
                residual=np.linalg.norm(x@affine-y,axis=1)
                new=residual<4
                if np.array_equal(new,keep) or new.sum()<6:break
                keep=new
            hx=np.array([r['base_xy']+[1] for r in hold]);hy=np.array([r['center'] for r in hold])
            hres=hx@affine-hy
            out.update(affine=affine.tolist(),fit_inliers=int(keep.sum()),
                       fit_residual_arcsec=(residual*SCALE).tolist(),
                       held_out_residual_arcsec=(np.linalg.norm(hres,axis=1)*SCALE).tolist(),
                       held_out_rms_arcsec=float(np.sqrt(np.mean(np.sum(hres*hres,axis=1)))*SCALE))
            # Shape training uses only fit stars, with held-out stars reserved for validation.
            fitstamps=[stamps[r['source_id']] for r in fitrows]
            p=make_template(fitstamps)
            np.save(OUT/(rec['plate']+'-epsf.npy'),p)
            order=np.argsort([r['contrast'] for r in fitrows]);n=len(order)
            low=make_template([fitstamps[i] for i in order[:n//2]])
            high=make_template([fitstamps[i] for i in order[n//2:]])
            np.save(OUT/(rec['plate']+'-epsf-low.npy'),low)
            np.save(OUT/(rec['plate']+'-epsf-high.npy'),high)
            np.savez_compressed(OUT/(rec['plate']+'-reference-stamps.npz'),**stamps)
        reports.append(out)
        print(rec['plate'],'fit',out['fit_count'],'held out',out['held_out_count'],
              'gate',out['reference_gate_passed'],'RMS',out.get('held_out_rms_arcsec'),flush=True)
    (OUT/'reference-result.json').write_text(json.dumps(dict(method=__doc__,records=reports),indent=2)+'\n')


def fit_components(z,xx,yy,positions,psf,plane=True,omit=(),extra=None):
    ids=[i for i in range(len(positions)) if i not in omit]
    columns=[map_coordinates(psf,[yy-positions[i,1]+20,xx-positions[i,0]+20],
                             order=1,mode='constant',cval=0).ravel() for i in ids]
    if extra is not None:
        columns.append(map_coordinates(psf,[yy-extra[1]+20,xx-extra[0]+20],order=1,mode='constant',cval=0).ravel())
    design=np.column_stack(columns)
    background=np.column_stack([np.ones(z.size),
        (xx.ravel()-xx.mean())/20,(yy.ravel()-yy.mean())/20]) if plane else np.ones((z.size,1))
    q,_=np.linalg.qr(background,mode='reduced')
    a=design-q@(q.T@design);b=z.ravel()-q@(q.T@z.ravel())
    amps,_=nnls(a,b,maxiter=10000)
    bg=np.linalg.lstsq(background,z.ravel()-design@amps,rcond=None)[0]
    residual=z.ravel()-design@amps-background@bg
    coefficients=np.zeros(len(positions))
    coefficients[ids]=amps[:len(ids)]
    return dict(rss=float(residual@residual),rms=float(np.sqrt(np.mean(residual**2))),
                coefficients=coefficients,background=bg,residual=residual.reshape(z.shape),
                extra_amplitude=float(amps[-1]) if extra is not None else None)


def target_fits():
    refs=json.loads((OUT/'reference-result.json').read_text())
    records={r['plate']:r for r in REG['records']}
    target=CAT[CAT.source_id==TARGET].iloc[0]
    distance=np.hypot(CAT.x-target.x,CAT.y-target.y)*SCALE
    local=CAT[distance<=75].copy().reset_index(drop=True)
    local['distance_arcsec']=distance[distance<=75].to_numpy()
    ti=int(np.flatnonzero(local.source_id==TARGET)[0])
    near=local[(local.source_id!=TARGET)&(local.distance_arcsec<40)].sort_values('distance_arcsec')
    alternatives=list(near.index)
    results=[]
    for r in refs['records']:
        if not r['reference_gate_passed']:
            results.append(dict(plate=r['plate'],status='reference_gate_failed'));continue
        a=fits.getdata(ROOT/r['input_file']).astype(float)
        affine=np.array(r['affine']);coords=np.c_[local.x,local.y,np.ones(len(local))]@affine
        cx,cy=np.rint(coords[ti]).astype(int)
        yy,xx=np.mgrid[cy-20:cy+21,cx-20:cx+21];z=a[cy-20:cy+21,cx-20:cx+21]
        normalizer=float(np.median(records[r['plate']]['validation_aperture_contrasts']))
        variants=[]
        for shape in ['','-low','-high']:
            p=np.load(OUT/(r['plate']+'-epsf'+shape+'.npy'))
            for smoothing in [0,1]:
                psf=gaussian_filter(p,smoothing) if smoothing else p.copy()
                for plane in [True,False]:
                    full=fit_components(z,xx,yy,coords,psf,plane)
                    omitted={}
                    for i in [ti,*alternatives]:
                        other=fit_components(z,xx,yy,coords,psf,plane,omit=[i])
                        omitted[local.source_id.iloc[i]]=dict(rss=other['rss'],
                            fraction_rss_reduction=1-full['rss']/other['rss'])
                    variants.append(dict(shape=shape or 'all',smoothing_pixels=smoothing,
                        background='plane' if plane else 'constant',rss=full['rss'],rms=full['rms'],
                        component_contrast={s:float(v/normalizer) for s,v in zip(local.source_id,full['coefficients'])},
                        omit=omitted))
                    if shape=='' and smoothing==0 and plane:
                        np.savez_compressed(OUT/(r['plate']+'-target-fit.npz'),data=z,
                            model=z-full['residual'],residual=full['residual'],xx=xx,yy=yy,coords=coords)
        # Fixed coarse location grid followed by a small subpixel neighborhood.
        # All other catalog amplitudes remain nuisance terms at fixed positions.
        psf=np.load(OUT/(r['plate']+'-epsf.npy'))
        profile=[]
        for dx in range(-20,21,4):
            for dy in range(-20,21,4):
                position=coords[ti]+[dx,dy]
                f=fit_components(z,xx,yy,coords,psf,True,omit=[ti],extra=position)
                profile.append(dict(dx_pixels=dx,dy_pixels=dy,rss=f['rss'],amplitude=f['extra_amplitude']))
        best=min(profile,key=lambda x:x['rss'])
        fine=[]
        for dx in np.arange(best['dx_pixels']-3,best['dx_pixels']+3.1,1):
            for dy in np.arange(best['dy_pixels']-3,best['dy_pixels']+3.1,1):
                position=coords[ti]+[dx,dy]
                f=fit_components(z,xx,yy,coords,psf,True,omit=[ti],extra=position)
                fine.append(dict(dx_pixels=float(dx),dy_pixels=float(dy),rss=f['rss'],amplitude=f['extra_amplitude']))
        best=min(profile+fine,key=lambda x:x['rss'])
        distances={local.source_id.iloc[i]:float(np.linalg.norm(coords[ti]+[best['dx_pixels'],best['dy_pixels']]-coords[i])*SCALE) for i in [ti,*alternatives]}
        result=dict(plate=r['plate'],target_xy=coords[ti].tolist(),
            affine=affine.tolist(),held_out_rms_arcsec=r['held_out_rms_arcsec'],
            components=len(local),normalizer_median_four_control_contrast=normalizer,
            variants=variants,profile_grid=profile,profile_fine=fine,best_profile=best,
            best_profile_distance_to_candidates_arcsec=distances)
        results.append(result)
        print(r['plate'],'target contrast',variants[0]['component_contrast'][TARGET],
              'RSS reduction',variants[0]['omit'][TARGET]['fraction_rss_reduction'],
              'profile distances',distances,flush=True)
    (OUT/'target-result.json').write_text(json.dumps(dict(
        interpretation='Empirical photographic morphology; linear-component fits are not physical flux deblending.',
        catalog=local.fillna('').to_dict('records'),target_id=TARGET,
        alternative_ids=list(near.source_id),records=results),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--references',action='store_true');parser.add_argument('--target',action='store_true')
    args=parser.parse_args()
    if args.references:references()
    if args.target:target_fits()

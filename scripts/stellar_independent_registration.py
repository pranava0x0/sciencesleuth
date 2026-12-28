"""Independent point-source affine registration using Dec14 as alternate template.
Excludes target and original four reference stars from fitted features.
Photographic morphology only; no calibrated photometry.
"""
import json
from pathlib import Path
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.spatial import cKDTree
P=Path('rawdata/raw/new/stellar-depth')
records={r['plate']:r for r in json.loads((P/'registration-result.json').read_text())['records']}
w=WCS(fits.getheader('data/raw/new/v630-dnb03343.fits.gz'))
cats=json.loads(Path('data/raw/new/v630-controls-catalog.json').read_text())
excluded=np.array([[417,417]]+[list(w.world_to_pixel_values(float(c['ra_deg']),float(c['dec_deg']))) for c in cats])
ref=records['dnb03373']; refshift=np.array(ref['validation_median_offset_xy'])
def features(a, exclusions=()):
    h=gaussian_filter(a,2)-gaussian_filter(a,15)
    peak=(h==maximum_filter(h,17)) & (h>np.percentile(h,98))
    peak[:35]=False;peak[-35:]=False;peak[:,:35]=False;peak[:,-35:]=False
    yy,xx=np.where(peak);order=np.argsort(h[yy,xx])[::-1];out=[]
    for k in order:
        x,y=xx[k],yy[k]
        if any(np.linalg.norm(np.array([x,y])-v)<45 for v in exclusions):continue
        patch=h[y-5:y+6,x-5:x+6];weight=np.maximum(patch-np.min(patch),0);gy,gx=np.mgrid[-5:6,-5:6]
        out.append([x+np.sum(weight*gx)/weight.sum(),y+np.sum(weight*gy)/weight.sum()])
        if len(out)>=100:break
    return np.array(out)
reference=features(fits.getdata(ref['input_file']).astype(float),excluded+refshift)
out=[]
for name in ['dnb03329','dnb03344']:
    row=records[name];a=fits.getdata(row['input_file']).astype(float);pts=features(a)
    # All pairs vote for translation; no initial shift from original registration.
    differences=(pts[:,None,:]-reference[None,:,:]).reshape(-1,2)
    histogram,xe,ye=np.histogram2d(differences[:,0],differences[:,1],bins=np.arange(-500,501,10))
    i,j=np.unravel_index(histogram.argmax(),histogram.shape);initial=np.array([(xe[i]+xe[i+1])/2,(ye[j]+ye[j+1])/2])
    tree=cKDTree(pts);distance,idx=tree.query(reference+initial);keep=distance<12
    src=reference[keep];dst=pts[idx[keep]]
    # Remove duplicate nearest-neighbor assignments before robust affine fitting.
    _,unique=np.unique(idx[keep],return_index=True);src=src[unique];dst=dst[unique]
    rng=np.random.default_rng(99141);best=None
    X=np.column_stack([src,np.ones(len(src))])
    for trial in range(1500):
        sample=rng.choice(len(src),3,replace=False)
        if abs(np.linalg.det(X[sample]))<100:continue
        fit=np.linalg.solve(X[sample],dst[sample]);res=np.linalg.norm(X@fit-dst,axis=1);good=res<4
        rank=(good.sum(),-np.median(res[good]) if good.any() else -999)
        if best is None or rank>best[0]:best=(rank,good)
    good=best[1];fit=np.linalg.lstsq(X[good],dst[good],rcond=None)[0]
    residual=X[good]@fit-dst[good]
    prediction=np.r_[np.array([417,417])+refshift,1]@fit
    measured=np.array([row['target_centroid']['x'],row['target_centroid']['y']])
    out.append(dict(plate=name,reference_plate='dnb03373',reference_features=len(reference),new_features=len(pts),initial_translation=initial.tolist(),affine=fit.tolist(),matched_stars=int(good.sum()),fit_rms_arcsec=float(np.sqrt(np.mean(np.sum(residual**2,axis=1)))*1.44),predicted_target_xy=prediction.tolist(),centroid_separation_arcsec=float(np.linalg.norm(prediction-measured)*1.44),matched_reference_xy=src[good].tolist(),matched_new_xy=dst[good].tolist()))
(P/'independent-registration.json').write_text(json.dumps({'method':__doc__,'results':out},indent=2)+'\n')
print(json.dumps([{k:v for k,v in r.items() if not k.startswith('matched_') or k=='matched_stars'} for r in out],indent=2))

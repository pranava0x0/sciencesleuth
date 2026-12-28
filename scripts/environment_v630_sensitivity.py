"""Complete frozen leave-one-reference-out and original-transform sensitivity."""
import json
import numpy as np
import pandas as pd
from astropy.io import fits
from environment_v630_localization import ROOT,INPUT,OUT,CAT,TARGET,SCALE,fit_components,make_template

ref=json.loads((OUT/'reference-result.json').read_text())
res=json.loads((OUT/'target-result.json').read_text())
old={r['plate']:r for r in json.loads((INPUT/'registration-result.json').read_text())['records']}
primary={r['plate']:r for r in res['records']}
local=pd.DataFrame(res['catalog'])
ti=int(np.flatnonzero(local.source_id==TARGET)[0])
records=[]
for r in ref['records']:
    plate=r['plate'];data=np.load(OUT/(plate+'-target-fit.npz'))
    z=data['data'];xx=data['xx'];yy=data['yy'];coords=data['coords']
    normalizer=primary[plate]['normalizer_median_four_control_contrast']
    stamps=np.load(OUT/(plate+'-reference-stamps.npz'))
    ids=[s['source_id'] for s in r['reference_rows'] if s.get('group')=='fit']
    loo=[]
    for omit in ids:
        psf=make_template([stamps[s] for s in ids if s!=omit])
        full=fit_components(z,xx,yy,coords,psf)
        absent=fit_components(z,xx,yy,coords,psf,omit=[ti])
        loo.append(dict(omitted_reference=omit,target_contrast=float(full['coefficients'][ti]/normalizer),
                        fraction_rss_reduction=1-full['rss']/absent['rss']))
    # Original independent four-star median translation, with the same propagated Gaia catalog.
    translation=np.array(old[plate]['validation_median_offset_xy'])
    op=local[['x','y']].to_numpy()+translation
    a=fits.getdata(ROOT/r['input_file']).astype(float)
    cx,cy=np.rint(op[ti]).astype(int);oy,ox=np.mgrid[cy-20:cy+21,cx-20:cx+21]
    oz=a[cy-20:cy+21,cx-20:cx+21];psf=np.load(OUT/(plate+'-epsf.npy'))
    full=fit_components(oz,ox,oy,op,psf);absent=fit_components(oz,ox,oy,op,psf,omit=[ti])
    profile=[]
    for dx in range(-12,13,2):
        for dy in range(-12,13,2):
            fit=fit_components(oz,ox,oy,op,psf,omit=[ti],extra=op[ti]+[dx,dy])
            profile.append((fit['rss'],dx,dy))
    _,dx,dy=min(profile)
    alternate=dict(target_contrast=float(full['coefficients'][ti]/normalizer),
        fraction_rss_reduction=1-full['rss']/absent['rss'],
        target_position_difference_from_affine_arcsec=float(np.linalg.norm(op[ti]-coords[ti])*SCALE),
        best_profile_offset_xy_pixels=[dx,dy],best_profile_offset_arcsec=float(np.hypot(dx,dy)*SCALE),
        note='Two-pixel grid sensitivity over +/-12 pixels; distinct from primary finer profile grid.')
    records.append(dict(plate=plate,leave_one_reference_out=loo,original_translation=alternate))
    print(plate,'LOO contrast',min(x['target_contrast'] for x in loo),max(x['target_contrast'] for x in loo),
          'old translation contrast',alternate['target_contrast'],flush=True)
(OUT/'sensitivity-result.json').write_text(json.dumps(dict(records=records),indent=2)+'\n')

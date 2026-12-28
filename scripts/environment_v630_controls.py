"""Held-out empirical-shape injection and off-target temporal controls.

All contrast statistics are photographic image proxies, not physical fluxes.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from astropy.io import fits
from scipy.ndimage import map_coordinates
from environment_v630_localization import ROOT,INPUT,OUT,CAT,TARGET,SCALE,REFIDS,fit_components,make_template

EVENT={'dnb03343','dnb03344','dnb03373'}
QUIET={'dnb03315','dnb03329','dnb03400'}
REF=json.loads((OUT/'reference-result.json').read_text())
RESULT=json.loads((OUT/'target-result.json').read_text())
RECORDS={r['plate']:r for r in RESULT['records']}
TARGET_INDEX=next(i for i,c in enumerate(RESULT['catalog']) if c['source_id']==TARGET)


def injections():
    strength=float(np.median([RECORDS[x]['variants'][0]['component_contrast'][TARGET] for x in EVENT]))
    allrows=[]
    for ref in REF['records']:
        plate=ref['plate']
        if plate not in QUIET:continue
        rec=RECORDS[plate]
        data=np.load(OUT/(plate+'-target-fit.npz'))
        z=data['data'];baseline=data['model'];xx=data['xx'];yy=data['yy'];coords=data['coords']
        psf=np.load(OUT/(plate+'-epsf.npy'))
        grid=np.array([[dx,dy] for dx in range(-30,31) for dy in range(-30,31)],dtype=float)+coords[TARGET_INDEX]
        design=np.stack([map_coordinates(psf,[yy-y+20,xx-x+20],order=1,mode='constant',cval=0).ravel() for x,y in grid],axis=1)
        b=np.c_[np.ones(z.size),(xx.ravel()-xx.mean())/20,(yy.ravel()-yy.mean())/20]
        q,_=np.linalg.qr(b,mode='reduced')
        projected=design-q@(q.T@design)
        norm=np.sum(projected*projected,axis=0)
        norm[norm<1e-15]=np.inf
        stars=np.load(OUT/(plate+'-reference-stamps.npz'))
        held=[r for r in ref['reference_rows'] if r.get('group')=='held_out']
        candidates=[TARGET,*RESULT['alternative_ids']]
        for source_id in candidates:
            idx=next(i for i,c in enumerate(RESULT['catalog']) if c['source_id']==source_id)
            truth=coords[idx]
            for star in held:
                shape=make_template([stars[star['source_id']]])
                shape_at=map_coordinates(shape,[yy-truth[1]+20,xx-truth[0]+20],order=1,mode='constant',cval=0)
                for scale in [.5,1,1.5]:
                    amplitude=strength*rec['normalizer_median_four_control_contrast']*scale
                    for clipping in [False,True]:
                        synthetic=z+amplitude*shape_at
                        if clipping:synthetic=np.minimum(synthetic,ref['image_99_9_percentile'])
                        residual=(synthetic-baseline).ravel()
                        residual-=q@(q.T@residual)
                        dot=np.maximum(projected.T@residual,0)
                        gain=dot*dot/norm
                        best=int(np.argmax(gain));recovered=grid[best]
                        distances=np.linalg.norm(coords[[next(i for i,c in enumerate(RESULT['catalog']) if c['source_id']==s) for s in candidates]]-recovered,axis=1)*SCALE
                        error=float(np.linalg.norm(recovered-truth)*SCALE)
                        allrows.append(dict(plate=plate,injected_source=source_id,
                            held_out_shape=star['source_id'],relative_amplitude=scale,
                            clipped=clipping,truth_xy=truth.tolist(),recovered_xy=recovered.tolist(),
                            error_arcsec=error,within5=error<=5,
                            nearest_recovered_candidate=candidates[int(np.argmin(distances))]))
        print('Injection plate complete',plate,'cases',len(allrows),flush=True)
    summary=[]
    for source in [TARGET,*RESULT['alternative_ids']]:
        rows=[r for r in allrows if r['injected_source']==source]
        summary.append(dict(source_id=source,cases=len(rows),within5=sum(r['within5'] for r in rows),
            fraction_within5=sum(r['within5'] for r in rows)/len(rows),
            maximum_error_arcsec=max(r['error_arcsec'] for r in rows),
            correctly_identified=sum(r['nearest_recovered_candidate']==source for r in rows)))
    nearest=RESULT['alternative_ids'][0]
    gate=all(s['fraction_within5']>=.9 for s in summary if s['source_id'] in [TARGET,nearest])
    output=dict(interpretation='Artificial additive photographic contrast with held-out empirical shapes; not a physical emulsion calibration.',
                nominal_event_target_contrast=strength,summary=summary,
                target_and_nearest_neighbor_gate_passed=gate,rows=allrows)
    (OUT/'injection-result.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)


def temporal_controls():
    target=CAT[CAT.source_id==TARGET].iloc[0]
    base=CAT[['x','y']].to_numpy()
    fitrefs={r['plate']:r for r in REF['records']}
    inside=np.ones(len(CAT),dtype=bool)
    for r in REF['records']:
        xy=np.c_[base,np.ones(len(base))]@np.array(r['affine'])
        inside&=(xy.min(axis=1)>45)&(xy.max(axis=1)<790)
    eligible=inside & (CAT.phot_g_mean_mag>=15.5)&(CAT.phot_g_mean_mag<=17.5)
    eligible&=np.hypot(CAT.x-target.x,CAT.y-target.y)*SCALE>=100
    eligible&=~CAT.source_id.isin(REFIDS)
    bright=base[CAT.phot_g_mean_mag<=15.5]
    candidates=[]
    for i in np.flatnonzero(eligible):
        dist=np.linalg.norm(bright-base[i],axis=1)*SCALE
        if np.any((dist>=15)&(dist<=40)):candidates.append(i)
    candidates=sorted(candidates,key=lambda i:CAT.source_id.iloc[i])
    if len(candidates)>30:candidates=[candidates[i] for i in np.linspace(0,len(candidates)-1,30,dtype=int)]
    (OUT/'temporal-control-selection.json').write_text(json.dumps(dict(
        selected_source_ids=[CAT.source_id.iloc[i] for i in candidates],
        minimum_required=10,selection_before_fitting=True),indent=2)+'\n')
    rows=[]
    for k,i in enumerate(candidates):
        source=CAT.iloc[i]
        local=CAT[np.hypot(CAT.x-source.x,CAT.y-source.y)*SCALE<=75].reset_index(drop=True)
        ti=int(np.flatnonzero(local.source_id==source.source_id)[0])
        values={}
        for plate,ref in fitrefs.items():
            a=fits.getdata(ROOT/ref['input_file']).astype(float)
            xy=np.c_[local.x,local.y,np.ones(len(local))]@np.array(ref['affine'])
            cx,cy=np.rint(xy[ti]).astype(int);yy,xx=np.mgrid[cy-20:cy+21,cx-20:cx+21]
            z=a[cy-20:cy+21,cx-20:cx+21]
            psf=np.load(OUT/(plate+'-epsf.npy'))
            f=fit_components(z,xx,yy,xy,psf,True)
            values[plate]=float(f['coefficients'][ti]/RECORDS[plate]['normalizer_median_four_control_contrast'])
        change=float(np.median([values[p] for p in EVENT])-np.median([values[p] for p in QUIET]))
        rows.append(dict(source_id=source.source_id,G=float(source.phot_g_mean_mag),contrast=values,
                         event_minus_quiet_contrast=change))
        print('Temporal control',k+1,'/',len(candidates),'change',round(change,2),flush=True)
    target_change=float(np.median([RECORDS[p]['variants'][0]['component_contrast'][TARGET] for p in EVENT])-
                        np.median([RECORDS[p]['variants'][0]['component_contrast'][TARGET] for p in QUIET]))
    above=sum(r['event_minus_quiet_contrast']>=target_change for r in rows)
    output=dict(controls=len(rows),target_event_minus_quiet_contrast=target_change,
                controls_at_least_as_large=above,fraction_at_least_as_large=above/len(rows) if rows else None,
                minimum_control_count_passed=len(rows)>=10,
                descriptive_gate_passed=len(rows)>=10 and above/len(rows)<=.1,
                caveat='Controls are not guaranteed astrophysically constant. This is not a calibrated false-alarm probability.',rows=rows)
    (OUT/'temporal-control-result.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({k:v for k,v in output.items() if k!='rows'},indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--injections',action='store_true');parser.add_argument('--temporal',action='store_true')
    args=parser.parse_args()
    if args.injections:injections()
    if args.temporal:temporal_controls()

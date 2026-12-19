"""Repeat injections with the actual per-position neighbor-refitting estimator.

Default always omits V630, exactly as real target profiles do. --symmetric omits
the injected candidate instead; it calibrates conditional source localization,
not blind identification. Neither changes the frozen 5-arcsec/90% threshold.
"""
import argparse
import json
import numpy as np
from scipy.ndimage import map_coordinates
from environment_v630_localization import OUT,TARGET,SCALE,fit_components,make_template

parser=argparse.ArgumentParser();parser.add_argument('--symmetric',action='store_true');args=parser.parse_args()
inj=json.loads((OUT/'injection-result.json').read_text())
target=json.loads((OUT/'target-result.json').read_text())
references={r['plate']:r for r in json.loads((OUT/'reference-result.json').read_text())['records']}
records={r['plate']:r for r in target['records']}
ti=next(i for i,c in enumerate(target['catalog']) if c['source_id']==TARGET)
nearest=target['alternative_ids'][0]
event={'dnb03343','dnb03344','dnb03373'}
observed_min_reduction=min(records[p]['variants'][0]['omit'][TARGET]['fraction_rss_reduction'] for p in event)
selected=[r for r in inj['rows'] if r['injected_source'] in [TARGET,nearest]]
rows=[];cached={}
for number,case in enumerate(selected):
    plate=case['plate'];rec=records[plate];ref=references[plate]
    if plate not in cached:
        data=np.load(OUT/(plate+'-target-fit.npz'))
        cached[plate]=(data,np.load(OUT/(plate+'-epsf.npy')),
                       np.load(OUT/(plate+'-reference-stamps.npz')))
    data,psf,stamps=cached[plate]
    z=data['data'];xx=data['xx'];yy=data['yy'];coords=data['coords']
    truth=np.array(case['truth_xy'])
    shape=make_template([stamps[case['held_out_shape']]])
    injected=map_coordinates(shape,[yy-truth[1]+20,xx-truth[0]+20],order=1,mode='constant',cval=0)
    amplitude=inj['nominal_event_target_contrast']*rec['normalizer_median_four_control_contrast']*case['relative_amplitude']
    synthetic=z+amplitude*injected
    if case['clipped']:synthetic=np.minimum(synthetic,ref['image_99_9_percentile'])
    omit=next(i for i,c in enumerate(target['catalog']) if c['source_id']==case['injected_source']) if args.symmetric else ti
    trials=[]
    for dx in range(-20,21,4):
        for dy in range(-20,21,4):
            fit=fit_components(synthetic,xx,yy,coords,psf,True,omit=[omit],extra=coords[ti]+[dx,dy])
            trials.append((fit['rss'],float(dx),float(dy)))
    _,bx,by=min(trials)
    for dx in np.arange(bx-3,bx+3.1,1):
        for dy in np.arange(by-3,by+3.1,1):
            fit=fit_components(synthetic,xx,yy,coords,psf,True,omit=[omit],extra=coords[ti]+[dx,dy])
            trials.append((fit['rss'],float(dx),float(dy)))
    rss,dx,dy=min(trials);recovered=coords[ti]+[dx,dy]
    full=fit_components(synthetic,xx,yy,coords,psf,True)
    no_target=fit_components(synthetic,xx,yy,coords,psf,True,omit=[ti])
    reduction=1-full['rss']/no_target['rss']
    distance=float(np.linalg.norm(recovered-truth)*SCALE)
    distance_target=float(np.linalg.norm(recovered-coords[ti])*SCALE)
    out={k:case[k] for k in ['plate','injected_source','held_out_shape','relative_amplitude','clipped']}
    out.update(recovered_xy=recovered.tolist(),truth_xy=truth.tolist(),error_arcsec=distance,
               within5=distance<=5,distance_to_v630_arcsec=distance_target,
               target_rss_reduction=float(reduction),
               target_contrast=float(full['coefficients'][ti]/rec['normalizer_median_four_control_contrast']),
               comparable_v630_localization=bool(distance_target<=5 and reduction>=observed_min_reduction))
    rows.append(out)
    if number%12==11:print('Cases',number+1,'/',len(selected),'mode','symmetric' if args.symmetric else 'actual V630 omission',flush=True)
summary=[]
for source in [TARGET,nearest]:
    a=[r for r in rows if r['injected_source']==source]
    summary.append(dict(source_id=source,cases=len(a),within5=sum(r['within5'] for r in a),
        fraction_within5=sum(r['within5'] for r in a)/len(a),
        median_error_arcsec=float(np.median([r['error_arcsec'] for r in a])),
        maximum_error_arcsec=max(r['error_arcsec'] for r in a),
        comparable_v630_localizations=sum(r['comparable_v630_localization'] for r in a)))
result=dict(estimator='Per-position NNLS refit of all other catalog amplitudes and a background plane.',
    mode='Omit the injected candidate: conditional localization, not blind identification' if args.symmetric else 'Always omit V630: identical to real target estimator; nearest-neighbor injections test false V630 localization',
    observed_minimum_event_target_rss_reduction=observed_min_reduction,
    nominal_5_arcsec_90percent_gate_passed=all(s['fraction_within5']>=.9 for s in summary),
    summary=summary,rows=rows,
    caveat='The injected neighbor is already a free nuisance in the actual-estimator mode; recovery error there is not a calibration of the neighbor total centroid. Additive density/clipping is not physical emulsion calibration.')
file=OUT/('injection-refit-symmetric-result.json' if args.symmetric else 'injection-refit-actual-result.json')
file.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)

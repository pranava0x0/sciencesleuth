"""Follow a fixed Sector 107 signal in earlier sectors; no discovery classification.
Inputs: frozen search result. Compare SAP/PDC, detrending windows, individual
events, local baselines and the same predicted ephemeris in older observations.
Preserve originals before parsing. A failed repeat is reported, not tuned away.
"""
import json,math,urllib.parse,xml.etree.ElementTree as ET
import numpy as np
from astropy.io import fits
from astropy.timeseries import BoxLeastSquares
from scipy.ndimage import median_filter
import novel_search as source
NS={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
def prepare(path,column,window,period,epoch,duration):
    with fits.open(path) as h:
        d=h[1].data
        ok=(d['QUALITY']==0)&np.isfinite(d['TIME'])&np.isfinite(d[column])&(d[column]>0)&np.isfinite(d[column+'_ERR'])&(d[column+'_ERR']>0)
        t=np.array(d['TIME'][ok],float);f=np.array(d[column][ok],float);e=np.array(d[column+'_ERR'][ok],float)
    order=np.argsort(t);t,f,e=t[order],f[order],e[order]
    out=[]
    for ids in np.split(np.arange(len(t)),np.flatnonzero(np.diff(t)>.5)+1):
        if len(ids)<100 or np.ptp(t[ids])<2*window:continue
        st,sf,se=t[ids],f[ids],e[ids]
        phase=(st-epoch+period/2)%period-period/2
        outside=np.abs(phase)>duration
        if outside.sum()<50:continue
        fill=np.interp(st,st[outside],sf[outside])
        width=max(3,int(window/np.median(np.diff(st)))//2*2+1)
        trend=median_filter(fill,size=width,mode='nearest')
        inner=(st>st[0]+window/2)&(st<st[-1]-window/2)
        out.extend(zip(st[inner],(sf/trend)[inner],(se/trend)[inner]))
    if not out:raise ValueError('No usable segments')
    t,f,e=np.array(out).T
    bins=np.floor((t-t.min())*72).astype(int);out=[]
    for b in np.unique(bins):
        m=bins==b;w=1/e[m]**2
        out.append((np.average(t[m],weights=w),np.average(f[m],weights=w),1/np.sqrt(w.sum())))
    t,f,e=np.array(out).T
    noise=1.4826*np.median(np.abs(np.diff(f)-np.median(np.diff(f))))/np.sqrt(2)
    return t,f,np.maximum(e,noise)
def fixed(t,f,e,period,epoch,duration):
    phase=(t-epoch+period/2)%period-period/2
    inside=np.abs(phase)<duration/2
    local=(np.abs(phase)>duration)&(np.abs(phase)<min(.6,period*.3))
    ids=np.rint((t-epoch)/period).astype(int);events=[]
    for event in np.unique(ids[inside]):
        a=inside&(ids==event);b=local&(ids==event)
        if a.sum()<3 or b.sum()<10:continue
        # Local slope handles residual variability around each event.
        x=t[b]-(epoch+event*period);weights=1/e[b]**2
        design=np.column_stack([np.ones(b.sum()),x]);cov=np.linalg.inv(design.T@(weights[:,None]*design))
        coeff=cov@(design.T@(weights*f[b]))
        wa=1/e[a]**2;xm=np.average(t[a]-(epoch+event*period),weights=wa)
        vec=np.array([1,xm]);depth=float(vec@coeff-np.average(f[a],weights=wa))
        err=float(np.sqrt(1/wa.sum()+vec@cov@vec))
        events.append(dict(event=int(event),time_btjd=float(epoch+event*period),bins=int(a.sum()),depth_ppm=depth*1e6,error_ppm=err*1e6,z=depth/err))
    if not events:return dict(events=[],depth_ppm=None,z=None)
    depths=np.array([r['depth_ppm'] for r in events]);errors=np.array([r['error_ppm'] for r in events]);w=1/errors**2
    depth=float(np.average(depths,weights=w));err=float(1/np.sqrt(w.sum()))
    loo=[]
    for j in range(len(events)):
        m=np.arange(len(events))!=j
        if m.any():loo.append(float(np.sum(w[m]*depths[m])/np.sqrt(w[m].sum())))
    return dict(events=events,depth_ppm=depth,error_ppm=err,z=depth/err,min_leave_one_event_out_z=min(loo) if loo else None)
def run(candidate=None):
    if candidate is None:
        frozen=json.loads((source.ROOT/'data/research/planet-search-107.json').read_text())
        candidate=next(r for r in frozen['ranked'] if r['tic']=='11637334')
    tid=candidate['tic'];period=candidate['period_days'];epoch=candidate['epoch_btjd'];duration=candidate['duration_hours']/24
    paths=[(candidate['sector'],source.save('followup/'+tid+'/discovery.fits',candidate['source']))];inventory=[]
    digits=tid.zfill(16);sub='/'.join(digits[i:i+4] for i in range(0,16,4))
    for sector in range(107,0,-1):
        if sector==candidate['sector']:continue
        prefix='tess/public/tid/s%04d/%s/'%(sector,sub)
        url='https://stpubdata.s3.amazonaws.com/?'+urllib.parse.urlencode({'list-type':2,'prefix':prefix,'max-keys':100})
        root=ET.fromstring(source.save('followup/'+tid+'/list-%03d.xml'%sector,url).read_bytes())
        if root.findtext('s:IsTruncated',namespaces=NS)!='false':raise ValueError('Truncated target listing')
        keys=[x.text for x in root.findall('s:Contents/s:Key',NS) if x.text.endswith('_lc.fits')]
        inventory.append(dict(sector=sector,files=keys))
        if keys and len(paths)<5:paths.append((sector,source.save('followup/'+tid+'/%03d.fits'%sector,'https://stpubdata.s3.amazonaws.com/'+sorted(keys)[-1])))
    results=[]
    for sector,path in paths:
        for column in ['PDCSAP_FLUX','SAP_FLUX']:
            for window in [.75,1.5,3.]:
                try:
                    t,f,e=prepare(path,column,window,period,epoch,duration)
                    row=dict(sector=sector,column=column,window_days=window,**fixed(t,f,e,period,epoch,duration))
                    if sector==candidate['sector'] and column=='PDCSAP_FLUX' and window==1.5:
                        model=BoxLeastSquares(t,f,e)
                        periods=1/np.linspace(1/13,1/.7,12000)[::-1];durations=np.arange(1,9)/24
                        power=model.power(periods,durations,objective='snr',oversample=5);j=int(np.argmax(power.power))
                        row['unconstrained_rescan']=dict(period=float(power.period[j]),duration_hours=float(power.duration[j]*24),z=float(power.depth_snr[j]))
                        row['inverted_max_z']=float(np.max(BoxLeastSquares(t,2-f,e).power(periods,durations,objective='snr',oversample=5).depth_snr))
                        # Phase bins retained for a reproducible plot.
                        phase=(t-epoch+period/2)%period-period/2
                        row['folded']=[dict(phase_hours=float(x*24),flux=float(y),error=float(z)) for x,y,z in zip(phase,f,e) if abs(x)<.5]
                    results.append(row)
                    source.emit('vet-progress-'+tid+'.json',dict(tic=tid,**row))
                except Exception as exc:results.append(dict(sector=sector,column=column,window_days=window,error=str(exc)))
    source.emit('planet-vetting-'+tid+'.json',dict(target=candidate,inventory=inventory,results=results,
        caveat='All sectors 1–107 inventoried; at most four newest available comparison sectors processed. Fixed discovery ephemeris; older-sector non-detections may reflect accumulated period uncertainty. No neighbor/pixel or catalog-complete validation. Formal errors do not include correlated noise. No planet established.'))
if __name__=='__main__':
    import sys
    if len(sys.argv)>1:
        for candidate in json.loads((source.ROOT/sys.argv[1]).read_text()):run(candidate)
    else:run()

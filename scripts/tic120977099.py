"""Targeted falsification checks; prior examination means this is not a blind test."""
import json,math,urllib.parse,xml.etree.ElementTree as ET
import numpy as np
from astropy.io import fits
from astropy.timeseries import BoxLeastSquares
from scipy.ndimage import median_filter
import novel_search as src
NS={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
def flatten(path,column,window):
    with fits.open(path) as h:
        d=h[1].data
        ok=(d['QUALITY']==0)&np.isfinite(d['TIME'])&np.isfinite(d[column])&(d[column]>0)&np.isfinite(d[column+'_ERR'])&(d[column+'_ERR']>0)
        t,f,e=[np.array(d[k][ok],float) for k in ['TIME',column,column+'_ERR']]
    out=[]
    for ids in np.split(np.arange(len(t)),np.flatnonzero(np.diff(t)>.5)+1):
        if len(ids)<100 or np.ptp(t[ids])<window*2:continue
        st,sf,se=t[ids],f[ids],e[ids]
        trend=median_filter(sf,size=max(3,int(window/np.median(np.diff(st)))//2*2+1),mode='nearest')
        m=(st>st[0]+window/2)&(st<st[-1]-window/2)
        out.extend(zip(st[m],(sf/trend)[m],(se/trend)[m]))
    t,f,e=np.array(out).T;out=[];bins=np.floor((t-t.min())*72).astype(int)
    for b in np.unique(bins):
        m=bins==b;w=1/e[m]**2
        out.append([np.average(t[m],weights=w),np.average(f[m],weights=w),1/np.sqrt(w.sum())])
    t,f,e=np.array(out).T
    noise=1.4826*np.median(np.abs(np.diff(f)-np.median(np.diff(f))))/np.sqrt(2)
    return t,f,np.maximum(e,noise)
def summary(t,f,e,p,d,epoch):
    s=BoxLeastSquares(t,f,e).compute_stats(p,d,epoch)
    return dict(depth_ppm=float(s['depth'][0]*1e6),formal_z=float(s['depth'][0]/s['depth'][1]),
        harmonic_delta_log_likelihood=float(s['harmonic_delta_log_likelihood']),
        odd_even_sigma=float(abs(s['depth_odd'][0]-s['depth_even'][0])/math.hypot(s['depth_odd'][1],s['depth_even'][1])),
        secondary_z=float(s['depth_phased'][0]/s['depth_phased'][1]))
def permute_blocks(t,f,e,rng):
    indices=np.arange(len(t))
    for ids in np.split(indices,np.flatnonzero(np.diff(t)>.1)+1):
        blocks=[ids[i:i+12] for i in range(0,len(ids),12)]
        indices[ids]=np.concatenate([blocks[k] for k in rng.permutation(len(blocks))])
    return f[indices],e[indices]
def run():
    prior=json.loads((src.ROOT/'data/research/repeat-vet-120977099.json').read_text())
    target=prior['target'];paths={}
    for sector,url in [(106,target['source'])]+[(r['sector'],'https://stpubdata.s3.amazonaws.com/'+r['files'][-1]) for r in prior['inventory'] if r['files']]:
        paths[sector]=src.save('target/%s-lc.fits'%sector,url)
    catalog=[]
    for name,url in [
        ('exofop-target.json','https://exofop.ipac.caltech.edu/tess/target.php?id=120977099&json'),
        ('exofop-files.txt','https://exofop.ipac.caltech.edu/tess/download_filelist.php?id=120977099&output=csv'),
        ('exofop-uploads.txt','https://exofop.ipac.caltech.edu/tess/download_uploads.php?target=120977099'),
        ('simbad.txt','https://simbad.cds.unistra.fr/simbad/sim-id?Ident=TIC%20120977099&output.format=ASCII')]:
        try:
            p=src.save('catalog/'+name,url);text=p.read_text()
            catalog.append(dict(file=str(p.relative_to(src.BASE)),url=url,text=text[:80000]))
        except Exception as exc:catalog.append(dict(url=url,error=str(exc)))
    src.emit('target-catalog.json',catalog)
    periods=1/np.linspace(1/10,1/.5,16000)[::-1];durations=np.arange(.5,10.1,.5)/24
    results=[];training=None
    for window in [.75,1.5,3.]:
        for column in ['PDCSAP_FLUX','SAP_FLUX']:
            arrays={s:flatten(p,column,window) for s,p in paths.items()}
            tt,ff,ee=arrays[106];power=BoxLeastSquares(tt,ff,ee).power(periods,durations,objective='snr',oversample=5)
            j=int(np.argmax(power.power));p,d,epoch=[float(x[j]) for x in [power.period,power.duration,power.transit_time]]
            row=dict(window=window,column=column,training_period=p,duration_hours=d*24,epoch=epoch,sectors={})
            for sector,(t,f,e) in arrays.items():
                row['sectors'][str(sector)]=dict(training_fit=summary(t,f,e,p,d,epoch),
                    original_ephemeris=summary(t,f,e,target['period_days'],target['duration_hours']/24,target['epoch_btjd']))
            if column=='PDCSAP_FLUX' and window==1.5:
                training=(p,d,epoch)
                row['inverted_max_z']=float(np.max(BoxLeastSquares(tt,2-ff,ee).power(periods,durations,objective='snr',oversample=5).depth_snr))
                rng=np.random.default_rng(120977099);maxima=[]
                # Reorder 4-hour blocks within each contiguous observing segment.
                # A paired permutation retains each sample's noise weight.
                class Identity:
                    def permutation(self,n):return np.arange(n)
                identity_f,identity_e=permute_blocks(tt,ff,ee,Identity())
                assert np.array_equal(identity_f,ff) and np.array_equal(identity_e,ee)
                identity_power=BoxLeastSquares(tt,identity_f,identity_e).power(periods,durations,objective='snr',oversample=5)
                assert np.array_equal(identity_power.depth_snr,power.depth_snr)
                fixture_t=np.arange(48)/72;fixture_f=np.arange(48,dtype=float);fixture_e=10.**(fixture_f%4)
                pf,pe=permute_blocks(fixture_t,fixture_f,fixture_e,np.random.default_rng(7))
                assert np.array_equal(pe,10.**(pf%4)), 'Flux and uncertainty pairing lost'
                print('NULL_SELF_CHECK passed',flush=True)
                for trial in range(64):
                    null,nullerr=permute_blocks(tt,ff,ee,rng)
                    maxima.append(float(np.max(BoxLeastSquares(tt,null,nullerr).power(periods,durations,objective='snr',oversample=5).depth_snr)))
                observed=float(power.depth_snr[j])
                row['block_null']=dict(block_hours=4,trials=64,maxima=maxima,observed_z=observed,exceedances=sum(x>=observed for x in maxima),
                    limit='Conditional null for this detrended light curve; blocks shorter than some tested dips; not survey-wide false-alarm probability.')
                for sector,(t,f,e) in arrays.items():
                    src.emit('plot-data-%s.json'%sector,dict(time=t.tolist(),flux=f.tolist(),error=e.tolist()))
            results.append(row);src.emit('deep-progress.json',row)
    pixels=[]
    for sector,path in paths.items():
        original=next(x['url'] for x in src.MANIFEST if x['file']==str(path.relative_to(src.BASE)))
        key=original.split('amazonaws.com/')[1].rsplit('/',1)[0]+'/'
        url='https://stpubdata.s3.amazonaws.com/?'+urllib.parse.urlencode({'list-type':2,'prefix':key,'max-keys':100})
        root=ET.fromstring(src.save('pixels/list-%s.xml'%sector,url).read_bytes())
        if root.findtext('s:IsTruncated',namespaces=NS)!='false':raise ValueError('Truncated pixel inventory')
        files=[x.text for x in root.findall('s:Contents/s:Key',NS) if x.text.endswith('_tp.fits')]
        if not files:pixels.append(dict(sector=sector,status='No target-pixel file in this exact archive prefix'));continue
        file=src.save('pixels/%s.fits'%sector,'https://stpubdata.s3.amazonaws.com/'+files[-1])
        with fits.open(file) as h:
            data=h[1].data;ok=(data['QUALITY']==0)&np.isfinite(data['TIME']);t=np.array(data['TIME'][ok],float);flux=np.array(data['FLUX'][ok],float)
            p,d,epoch=training;phase=(t-epoch+p/2)%p-p/2
            inside=np.abs(phase)<d/2;outside=(np.abs(phase)>d)&(np.abs(phase)<min(.8,p*.35))
            diff=np.nanmean(flux[outside],axis=0)-np.nanmean(flux[inside],axis=0)
            aperture=(h[2].data.astype(int)&2)>0
            from astropy.wcs import WCS
            try:position=[float(x) for x in WCS(h[2].header).all_world2pix([[target['ra'],target['dec']]],0)[0]]
            except Exception:position=None
            pixels.append(dict(sector=sector,inside_count=int(inside.sum()),outside_count=int(outside.sum()),target_xy=position,
                difference=np.where(np.isfinite(diff),diff,0).tolist(),aperture=aperture.astype(int).tolist(),
                limit='Descriptive global difference image; variability/background and ephemeris uncertainty are not removed. Not calibrated localization.'))
    src.emit('target-deep-check.json',dict(target=target,unmasked_detrending=results,pixels=pixels,
        limits='No astrophysical validation or planet claim; target was selected after prior data inspection. Null trials and pixel differences are diagnostics only.'))
if __name__=='__main__':run()

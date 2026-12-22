"""Bounded catalog and pixel checks for a survivor of the fresh-star screen."""
import json,hashlib,urllib.parse,xml.etree.ElementTree as ET
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
import novel_search as src
def run():
    prior=json.loads((src.ROOT/'data/research/fresh-vet-17632938.json').read_text())
    target=prior['target'];tid=target['tic']
    path=src.save('star/lightcurve.fits',target['source'])
    with fits.open(path) as h:
        header={k:h[1].header.get(k,h[0].header.get(k)) for k in ['CROWDSAP','FLFRCSAP','TESSMAG','RADIUS','TEFF']}
    # ExoFOP may include personal observer details. Save original locally but
    # emit only catalog identifiers and aggregate counts, never contacts/notes.
    url='https://exofop.ipac.caltech.edu/tess/target.php?id='+tid+'&json'
    catalog=src.save('private-catalog/target.json',url)
    obj=json.loads(catalog.read_text())
    cat=dict(source=url,sha256=hashlib.sha256(catalog.read_bytes()).hexdigest(),top_level_keys=sorted(obj))
    for key in ['basic_info','stellar_parameters']:
        value=obj.get(key)
        if isinstance(value,dict):
            cat[key]={k:v for k,v in value.items() if k.lower() in ['tic_id','ticid','tic','toi','ctoi','gaia','gaia_id','twomass','twomass_id','ra','dec','tmag','teff','radius']}
    cat['list_counts']={k:len(v) for k,v in obj.items() if isinstance(v,list)}
    # Keep the full response out of exported logs and artifact.
    src.emit('survivor-catalog.json',cat)
    prefix=target['source'].split('amazonaws.com/')[1].rsplit('/',1)[0]+'/'
    ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
    root=ET.fromstring(src.save('star/list.xml','https://stpubdata.s3.amazonaws.com/?'+urllib.parse.urlencode({'list-type':2,'prefix':prefix,'max-keys':100})).read_bytes())
    if root.findtext('s:IsTruncated',namespaces=ns)!='false':raise ValueError('Truncated target-pixel inventory')
    keys=[e.text for e in root.findall('s:Contents/s:Key',ns) if e.text.endswith('_tp.fits')]
    if not keys:raise ValueError('No target-pixel file for survivor')
    pixel_url='https://stpubdata.s3.amazonaws.com/'+keys[-1]
    pixel=src.save('star/pixels.fits',pixel_url)
    with fits.open(pixel) as h:
        data=h[1].data;good=(data['QUALITY']==0)&np.isfinite(data['TIME'])
        t=np.asarray(data['TIME'][good],float);f=np.asarray(data['FLUX'][good],float)
        aperture=(h[2].data.astype(int)&2)>0
        pos=WCS(h[2].header).all_world2pix([[target['ra'],target['dec']]],0)[0]
    period=target['period_days'];duration=target['duration_hours']/24;epoch=target['epoch_btjd']
    numbers=np.floor((t-epoch+period/2)/period).astype(int)
    differences=[];counts=[]
    for event in np.unique(numbers):
        center=epoch+event*period
        inside=np.abs(t-center)<duration/2
        before=(t>center-3*duration)&(t<center-duration)
        after=(t>center+duration)&(t<center+3*duration)
        if min(inside.sum(),before.sum(),after.sum())<10:continue
        # Adjacent two-sided baselines avoid a sector-wide in/out comparison.
        baseline=(np.nanmean(f[before],axis=0)+np.nanmean(f[after],axis=0))/2
        differences.append(baseline-np.nanmean(f[inside],axis=0))
        counts.append(dict(event=int(event),inside=int(inside.sum()),before=int(before.sum()),after=int(after.sum())))
    if len(differences)<3:raise ValueError('Too few locally bracketed events')
    stack=np.asarray(differences);mean=np.nanmean(stack,axis=0)
    sem=np.nanstd(stack,axis=0,ddof=1)/np.sqrt(len(stack))
    snr=np.divide(mean,sem,out=np.zeros_like(mean),where=sem>0)
    y,x=np.unravel_index(np.nanargmax(snr),snr.shape)
    ay,ax=np.nonzero(aperture)
    result=dict(target=target,header=header,source=pixel_url,input_sha256=hashlib.sha256(pixel.read_bytes()).hexdigest(),
        events=counts,target_xy=[float(z) for z in pos],aperture=aperture.astype(int).tolist(),
        difference=np.where(np.isfinite(mean),mean,0).tolist(),event_scatter_sem=np.where(np.isfinite(sem),sem,0).tolist(),
        peak_snr_xy=[int(x),int(y)],peak_pixel_formal_z=float(snr[y,x]),
        peak_offset_pixels=float(np.hypot(x-pos[0],y-pos[1])),
        caveat='Event-scatter diagnostic, not PRF fitting or a calibrated localization probability. Crowding, eclipsing binaries and instrumental repetition remain possible. Only one sector recovered.')
    src.emit('survivor-pixels.json',result)
if __name__=='__main__':run()

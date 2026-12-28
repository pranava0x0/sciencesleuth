"""Inspect the V630 Cas 1982 candidate in DASCH DR7 photometry and pixels.
A detection must recur on different plates near the target, survive comparison
stars and remain distinguishable from the archive's known quality warnings.
Photographic pixel intensities are used for shape/position, not CCD photometry.
"""
import csv,json,warnings,hashlib
from pathlib import Path
import numpy as np
from astropy.time import Time
from astropy.io import fits
from astropy.wcs import WCS
from scipy.optimize import least_squares
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
warnings.filterwarnings('ignore',message='ERFA function')
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs'
RA,DEC=357.2163264,51.4608792
PLATES=['dnb03276','dnb03315','dnb03343','dnb03373','dnb03400']
def load(name):return list(csv.DictReader(json.loads((RAW/name).read_text())))
def pid(r):return r['series']+r['plate_number'].zfill(5)
def number(x):return float(x) if x else None
def centroid(data,x,y):
    # Elliptical Gaussian + background plane, within 15 pixels of expected position.
    x0,y0=int(round(float(x))),int(round(float(y)));r=15
    z=data[y0-r:y0+r+1,x0-r:x0+r+1].astype(float)
    yy,xx=np.mgrid[-r:r+1,-r:r+1];bg=np.nanpercentile(z,25);amp=np.nanmax(z)-bg
    def model(p):
        a,dx,dy,sx,sy,theta,b,bx,by=p
        c,s=np.cos(theta),np.sin(theta);u=(xx-dx)*c+(yy-dy)*s;v=-(xx-dx)*s+(yy-dy)*c
        return a*np.exp(-.5*((u/sx)**2+(v/sy)**2))+b+bx*xx+by*yy
    start=[amp,0,0,6,6,0,bg,0,0]
    bounds=([0,-9,-9,2,2,-1.57,bg-amp,-amp/5,-amp/5],[amp*3,9,9,15,15,1.57,bg+amp,amp/5,amp/5])
    valid=np.isfinite(z)
    fit=least_squares(lambda p:(model(p)-z)[valid]/max(1,amp),start,bounds=bounds,loss='soft_l1',f_scale=.15)
    a,dx,dy,sx,sy,theta,b,bx,by=fit.x
    return dict(x=float(x0+dx),y=float(y0+dy),amplitude=float(a),sigma_x=float(sx),sigma_y=float(sy),residual_rms=float(np.std((model(fit.x)-z)[valid])),at_boundary=bool(abs(dx)>8.8 or abs(dy)>8.8))
def main():
    rows=load('v630-lc-0.json');detections=[r for r in rows if r['magcal_magdep']]
    controls=[load('v630-control-%d.json'%i) for i in range(4)]
    cats=json.loads((RAW/'v630-controls-catalog.json').read_text())
    measurements=[];pixels={}
    for plate in PLATES:
        row=next(r for r in rows if pid(r)==plate);date=Time(float(row['date_jd']),format='jd').isot[:10]
        with fits.open(RAW/f'v630-{plate}.fits.gz') as h:
            d=h[0].data.astype(float);w=WCS(h[0].header);pixels[plate]=d
            tx,ty=w.world_to_pixel_values(RA,DEC);tf=centroid(d,tx,ty)
            cf=[]
            for cat in cats:
                x,y=w.world_to_pixel_values(float(cat['ra_deg']),float(cat['dec_deg']));fit=centroid(d,x,y)
                cf.append(dict(id=cat['ref_text'],dx=fit['x']-float(x),dy=fit['y']-float(y),**fit))
            # Translation correction only; show control scatter rather than overclaim precision.
            dx=float(np.median([c['dx'] for c in cf]));dy=float(np.median([c['dy'] for c in cf]));scatter=float(np.sqrt(np.mean([(c['dx']-dx)**2+(c['dy']-dy)**2 for c in cf]))*1.44)
            residual=np.array([tf['x']-tx-dx,tf['y']-ty-dy])*1.44
        controlm=[]
        for cat,lc in zip(cats,controls):
            cr=next((r for r in lc if pid(r)==plate),None)
            vals=[float(r['magcal_magdep']) for r in lc if r['series']=='dnb' and r['magcal_magdep'] and 2445200<float(r['date_jd'])<2445700]
            med=float(np.median(vals))
            controlm.append(dict(source=cat['ref_text'],magnitude=number(cr['magcal_magdep']) if cr else None,local_median=med,residual=float(cr['magcal_magdep'])-med if cr and cr['magcal_magdep'] else None))
        measurements.append(dict(plate=plate,date=date,jd=float(row['date_jd']),magnitude=number(row['magcal_magdep']),uncertainty=number(row['magcal_local_rms']),limiting_magnitude=number(row['limiting_mag_local']),aflags=row['aflags'],local_bin_reject_flag=row['reject_flag'],detector_x=number(row['x_image']),detector_y=number(row['y_image']),image_centroid=tf,control_centroids=cf,corrected_offset_arcsec=residual.tolist(),control_registration_scatter_arcsec=scatter,controls=controlm))
    pair=[m for m in measurements if m['magnitude'] is not None]
    assert [m['plate'] for m in pair]==['dnb03343','dnb03373']
    assert 6<(pair[1]['jd']-pair[0]['jd'])<6.1
    # Both pass these independent checks; uncertain reference magnitude is expected for a variable.
    severe=(1<<7)|(1<<10)|(1<<25)|(1<<27)|(1<<28)
    assert all(int(m['aflags'])&severe==0 and int(m['local_bin_reject_flag'])==0 for m in pair)
    for plate in ['dnb03343','dnb03373']:
        meta=json.loads((RAW/f'v630-{plate}-meta.json').read_text());assert meta['plate_id']==plate
        assert meta['catalog_exposures'][0]['datetime'].startswith(next(m['date'] for m in pair if m['plate']==plate))
    data=dict(target='V630 Cas',coordinates_icrs_deg=[RA,DEC],ref_number='11012032332196',gsc_bin_index=150572214,source='https://dasch.cfa.harvard.edu/dr7/',catalog_rows=len(rows),catalog_detections=len(detections),measurements=measurements,all_detections=[dict(plate=pid(r),date=Time(float(r['date_jd']),format='jd').isot[:10],mag=number(r['magcal_magdep']),aflags=r['aflags'],local_bin_reject=r['reject_flag']) for r in detections],finding='Candidate outburst in December 1982. Two original plate scans contain a near-target source; date verified on the first jacket and metadata for both. No independent instrument confirmation yet.',novelty='Not among the 1950, 1992 and 2009 events discussed by Shears & Poyner (2009). Targeted literature search found no 1982 report; this is not proof of priority.',limits='Both detections are from Damons North Blue, so a shared systematic remains possible. Second epoch is close to the plate limit. Low-resolution photographic profiles cannot exclude an unresolved neighbor. Centroid fit errors are not a calibrated uncertainty; comparison-star scatter measures registration only. Live DASCH recheck on 20 December 2026: of 16 catalog detections, seven pass the same flag filter (two in 1950, two in 1982, and single plates in 1902, 1919 and 1929). The 1902, 1919 and 1929 entries are within 0.2 mag of their plate limits, at catalog offsets of 14.7, 7.7 and 3.4 arcsec, and their plates were not examined. Non-detections on 8 November 1982 (limit 14.53) and 8 and 10 January 1983 (limits 14.32, 14.21) are 0.1 to 0.5 mag deeper than the December measurements, so they do not bound the duration of an event peaking near B 14.',input_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [RAW/'v630-lc-0.json']+[RAW/f'v630-{p}.fits.gz' for p in PLATES]})
    (OUT/'data/stellar-outburst.json').write_text(json.dumps(data,indent=2)+'\n')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'figure.facecolor':'#fafbf9','axes.facecolor':'#fafbf9','axes.spines.top':False,'axes.spines.right':False})
    # Matching sky coordinates, fixed crop and black/white convention. Per-image percentiles
    # are labelled: morphology only; calibrated brightness is plotted separately.
    for mobile in [False,True]:
        ps=['dnb03315','dnb03343','dnb03373','dnb03400']
        fig,axes=plt.subplots(4 if mobile else 2,1 if mobile else 2,figsize=(5,16) if mobile else (10,9))
        for ax,p in zip(axes.flat,ps):
            m=next(m for m in measurements if m['plate']==p);a=pixels[p][355:480,355:480]
            ax.imshow(a,origin='lower',cmap='gray_r',vmin=np.nanpercentile(a,5),vmax=np.nanpercentile(a,99.5),extent=[-90,90,-90,90])
            # Crosshair outside the core leaves the measured object visible.
            for sign in [-1,1]:
                ax.plot([sign*17,sign*32],[0,0],color='#bd4425',lw=1.5);ax.plot([0,0],[sign*17,sign*32],color='#bd4425',lw=1.5)
            ax.set_title(m['date']+' · '+p,loc='left',fontsize=14);ax.set_xticks([]);ax.set_yticks([])
            label=f"B = {m['magnitude']:.2f}" if m['magnitude'] is not None else f"Not detected · limit {m['limiting_magnitude']:.2f}"
            ax.set_xlabel(label,fontsize=12);ax.plot([-75,-45],[-75,-75],color='#275441',lw=3);ax.text(-60,-70,'30″',ha='center',color='#275441',fontsize=12)
        fig.tight_layout(pad=1.5);fig.savefig(OUT/f'assets/stellar-plates{"-mobile" if mobile else ""}.png',dpi=170);plt.close(fig)
    fig,(ax,bx)=plt.subplots(2,1,figsize=(8,7),gridspec_kw={'height_ratios':[2,1]},sharex=True)
    for m in measurements:
        x=Time(m['jd'],format='jd').to_datetime()
        if m['magnitude'] is not None:ax.errorbar(x,m['magnitude'],yerr=m['uncertainty'],fmt='o',color='#275441',capsize=4)
        else:ax.scatter(x,m['limiting_magnitude'],marker='v',facecolors='none',edgecolors='#777',s=55);ax.annotate('',(x,m['limiting_magnitude']+.3),(x,m['limiting_magnitude']),arrowprops={'arrowstyle':'->','color':'#777'})
    ax.invert_yaxis();ax.set_ylabel('Photographic B magnitude');ax.set_title('V630 Cas · October 1982–January 1983',loc='left',fontsize=17);ax.grid(alpha=.2)
    for i in range(4):
        bx.plot([Time(m['jd'],format='jd').to_datetime() for m in measurements],[m['controls'][i]['residual'] for m in measurements],'.-',alpha=.8,label=f'Comparison {i+1}')
    bx.axhline(0,color='#aaa',lw=1);bx.set_ylabel('Comparison-star\nchange (mag)');bx.set_ylim(-.6,.6);bx.grid(alpha=.2);bx.legend(fontsize=8,ncol=2,loc='lower left')
    import matplotlib.dates as md
    bx.xaxis.set_major_formatter(md.DateFormatter('%d %b'));fig.tight_layout();fig.savefig(OUT/'assets/stellar-lightcurve.png',dpi=170);plt.close(fig)
    from PIL import Image
    jacket=Image.open(RAW/'v630-dnb03343-jacket_images.jpg')
    jacket.crop((3650,300,4850,1630)).resize((900,998)).save(OUT/'assets/stellar-jacket.jpg',quality=92)
    print('V630 candidate',[(m['date'],m['magnitude'],m['uncertainty'],m['corrected_offset_arcsec'],m['control_registration_scatter_arcsec']) for m in pair])
if __name__=='__main__':main()

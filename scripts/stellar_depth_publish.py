"""Render original registered plate pixels and publish bounded follow-up results."""
import json
from pathlib import Path
import numpy as np
from astropy.io import fits
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path('rawdata/raw/new/stellar-depth'); D=Path('docs')
data=json.loads((P/'registration-result.json').read_text())
lookup={r['plate']:r for r in data['records']}
order=['dnb03315','dnb03329','dnb03343','dnb03344','dnb03373','dnb03400']
labels=['8 Nov 1982','16 Nov 1982','8 Dec · 01:07 UTC','8 Dec · 01:45 UTC','14 Dec 1982','8 Jan 1983']
for mobile in [False,True]:
    fig,axs=plt.subplots(3 if mobile else 2,2 if mobile else 3,figsize=(6,8.3) if mobile else (12,7.6),facecolor='#f8faf7')
    for ax,plate,label in zip(axs.flat,order,labels):
        r=lookup[plate];a=fits.getdata(r['input_file']).astype(float)
        x,y=np.rint(np.array([417,417])+np.array(r['validation_median_offset_xy'])).astype(int)
        cut=a[y-65:y+65,x-65:x+65]
        ax.imshow(cut,origin='lower',cmap='gray_r',interpolation='nearest',vmin=np.percentile(cut,5),vmax=np.percentile(cut,99.5),extent=[-93.6,93.6,-93.6,93.6])
        for sign in [-1,1]:
            ax.plot([sign*20,sign*34],[0,0],color='#d9432c',lw=1.5)
            ax.plot([0,0],[sign*20,sign*34],color='#d9432c',lw=1.5)
        ax.set_title(label,fontsize=12,pad=7);ax.set_xticks([]);ax.set_yticks([])
        ax.text(.035,.035,plate.upper().replace('DNB0','DNB '),transform=ax.transAxes,fontsize=9,color='black',bbox=dict(facecolor='white',alpha=.8,edgecolor='none',pad=3))
    fig.tight_layout(pad=.7,h_pad=1)
    fig.savefig(D/'assets'/('stellar-six-plates'+('-mobile' if mobile else '')+'.png'),dpi=160)
    plt.close(fig)
data['independent_registration']=json.loads((P/'independent-registration.json').read_text())
data['neighbor_models']={name:json.loads((P/name).read_text()) for name in ['deblend-result.json','deblend-result-faint-wide.json']}
data['sources']={'exposure_inventory':'https://dasch.cfa.harvard.edu/dr7/data-products/','new_plate':'https://api.starglass.cfa.harvard.edu/public/plates/p/dnb03344','gaia':'https://gea.esac.esa.int/archive/'}
(D/'data/stellar-depth.json').write_text(json.dumps(data,indent=2)+'\n')
html='''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>V630 Cas in December 1982 — Science Sleuth</title><link rel="stylesheet" href="style.css?v=6"><link rel="stylesheet" href="case.css"></head><body><header><h1><a href="./">Science Sleuth</a></h1><nav><a href="./">Investigations</a><a href="kepler.html">Kepler</a></nav></header><main class="case"><p class="category">Stellar outbursts</p><h2>A possible 1982 outburst of V630 Cas</h2><p>A third photographic plate shows the source on 8 December. Three November–January comparison plates show much less contrast at the same position. All six came from one telescope.</p>
<figure><a href="assets/stellar-six-plates.png"><picture><source media="(max-width:700px)" srcset="assets/stellar-six-plates-mobile.png"><img src="assets/stellar-six-plates.png" alt="Six original plate cutouts in date order. A dark source appears at the red crosshairs on both December 8 plates and on December 14; it is much weaker on the November and January plates."></picture></a><figcaption>Harvard / DASCH scans; red marks locate V630 Cas. Each field spans 3.1 arcminutes. Contrast is adjusted separately; image darkness is not calibrated brightness.</figcaption></figure>
<details><summary>What the third plate adds</summary><p>DNB 3344 began 38 minutes after DNB 3343 on 8 December 1982. Its catalog coordinates put the field about six arcminutes off target. Aligning the surrounding stars recovers the same source on a distinct plate.</p><p>Two registration methods agree. One masks the target and four comparison stars before matching the field. A second uses 19 other stars and the 14 December plate: the source falls 1.4″ from the predicted position, with 3.1″ scatter among the fitted stars. Neither number is a formal positional uncertainty.</p><p>The nearest other Gaia source is 20.2″ away, comparable to the image width. Models containing the known neighbors fit all three December images better when a component at V630 Cas is included. This weakens a neighbor-only explanation under that model; it does not fully resolve the stars.</p></details>
<details><summary>Brightness, dates and remaining checks</summary><figure><a href="assets/stellar-lightcurve.png"><img loading="lazy" src="assets/stellar-lightcurve.png" alt="Two calibrated December measurements near B magnitude 14.1 and 14.0, with earlier and later nondetection limits and comparison stars."></a><figcaption>The original two catalog measurements: B = 14.11 ± 0.19 and 14.03 ± 0.48. No calibrated magnitude is available for the third plate.</figcaption></figure><p>The original light-curve search covered 4,866 rows; the follow-up searched 19,708 exposure records. The first plate’s handwritten jacket confirms its date and records past water damage. DNB 3344 and DNB 3373 dates come from archive metadata; their jackets were unavailable.</p><p>All three December plates used Damons North Blue. Shared photographic defects, nonlinear brightness response and blending remain possible. Confirmation from another instrument is still missing.</p><p><a href="https://arxiv.org/html/2609.30669v1">A September 2026 study</a> still lists only the 1950, 1992 and 2009 eruptions, as does <a href="https://arxiv.org/abs/0911.1326">the 2009 history</a>. Targeted searches found no 1982 report; this does not establish first discovery.</p></details>
<details><summary>Data and code</summary><p><a href="https://api.starglass.cfa.harvard.edu/public/plates/p/dnb03344">Third plate record</a> · <a href="https://dasch.cfa.harvard.edu/dr7/data-products/">DASCH documentation</a> · <a href="data/stellar-depth.json">Registration, neighbor tests and hashes</a> · <a href="data/stellar-outburst.json">Original photometry</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/environment_stellar_depth.py">Field alignment</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/stellar_independent_registration.py">Independent registration</a></p><p>Photographic contrast ratios and Gaussian fits test image morphology. They are not flux measurements or detection significances. The four reference stars and the target were excluded from the field-alignment fit. Adding fainter Gaia sources and allowing broader image profiles preserved the December result.</p></details>
</main><footer><a href="./">Science Sleuth</a><span>Data retrieved 18 December 2026</span></footer></body></html>'''
(D/'stellar.html').write_text(html)
index=(D/'index.html').read_text().replace('src="assets/stellar-plates.png"','src="assets/stellar-six-plates.png"').replace('alt="Four photographic plates comparing November, December and January observations."','alt="Six photographic plates, including three December images of the candidate source."').replace('Two plates, six days apart. Independent confirmation is still missing.','A third plate supports the December signal. Confirmation from another telescope is still missing.')
(D/'index.html').write_text(index)

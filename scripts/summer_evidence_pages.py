"""Build the four review pages from aggregate receipts without using the network."""
import base64
from html import escape
import json
from pathlib import Path
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT/'docs'
DATA = ROOT/'data/research'
REPO = 'https://github.com/pranava0x0/sciencesleuth/blob/main/'
TITLES = {
    'print-recovery':'Can a missing strip fool a paper reconstruction?',
    'robert-island':'Did satellites repeatedly see the same ground on Robert Island?',
    'papyrus-photos':'Which Heqanakht letter does this photograph show?',
    'dc-voucher-pairs':'Why do two DC payment rows show the full order amount?'
}
CATEGORIES = ['Documents · Print reconstruction','Environment · Antarctica',
              'Documents · Egyptian papyri','DC spending · Payment records']


METHOD_TESTS = '<section class="related"><h3>Method tests</h3><a href="method-tests.html">See all method tests</a></section>'


def load(name):
    return json.loads((DATA/(name+'.json')).read_text())


def link(url,label):
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def sources(links,files):
    refs = links+[(REPO+'data/research/'+f+'.json',label) for f,label in files]
    return '<ul class="sources">'+''.join('<li>'+link(*r)+'</li>' for r in refs)+'</ul>'


def table(title,head,rows):
    s = '<table><caption>'+title+'</caption><thead><tr>'
    s += ''.join(f'<th scope="col">{h}</th>' for h in head)+'</tr></thead><tbody>'
    for label,*cells in rows:
        s += f'<tr><th scope="row">{label}</th>'+''.join(f'<td>{v}</td>' for v in cells)+'</tr>'
    return s+'</tbody></table>'


def choices(title,panels):
    controls,views = [],[]
    for i,(label,content) in enumerate(panels):
        key = 'abc'[i]
        checked = ' checked' if i==0 else ''
        controls.append(f'<label><input type="radio" name="comparison" value="{key}"{checked}>{label}</label>')
        views.append(f'<div class="view {key}">{content}</div>')
    return f'<fieldset><legend>{title}</legend>'+''.join(controls+views)+'</fieldset>'


def bar(label,value,ratio,rust=False):
    cls = 'track rust' if rust else 'track'
    return (f'<div class="scale"><span>{label}</span><strong>{value}</strong>'
            f'<span class="{cls}" aria-hidden="true"><i style="width:{ratio*100:.5f}%"></i></span></div>')


def prints():
    d = load('fragment-alignment')
    shifted = d['trials']['shifted']
    panels = []
    for key,label in [('search','Search up and down'),('full','No search'),('trim','Trim only')]:
        t = shifted[key]
        hits = {(r[0],r[1]) for r in t['rows'] if r[15] and r[12]}
        eligible = [0,1,4,5,6,9,10]
        grid = '<div class="strip"><b>Print</b>'+''.join(f'<strong>{i}</strong>' for i in eligible)+'<b>Σ</b></div>'
        summary = []
        for src in d['sources']:
            flags = [(src['object'],i) in hits for i in eligible]
            name = src['accession']
            positions = ', '.join(str(i) for i,yes in zip(eligible,flags) if yes)
            summary.append(f'{name} {sum(flags)}' + (' after strips '+positions if positions else ''))
            cells = ''.join('<span class="hit">✓</span>' if yes else '<span>·</span>' for yes in flags)
            grid += f'<div class="strip"><b>{name}</b>{cells}<strong>{sum(flags)}</strong></div>'
        desc = label+'. Correct joins out of seven by print. '+'. '.join(summary)+'.'
        panels.append((label,f'<p class="total">{len(hits)} of 70 joins recovered</p>'
            f'<div role="img" aria-label="{desc}">{grid}</div>'
            f'<p class="note">{label}. No incorrect joins accepted. Each check marks a correct join to the right of the numbered strip. Dots are missed joins. The last column totals each row.</p>'))
    native = load('fragment-native')['fragment-alignment']
    rows = [(label,d['trials']['aligned'][k]['accepted_correct'],shifted[k]['accepted_correct'],
             native['shifted_'+k]['correct']) for k,label in
            [('full','No search'),('trim','Trim only'),('search','Vertical search')]]
    evidence = sources([('https://www.metmuseum.org/hubs/open-access','The Met Open Access program'),
        ('https://www.metmuseum.org/art/collection/search/36563','Mariko, the print with no recovered joins')],
        [('fragment-borders','First ten prints and edge decisions'),('fragment-alignment','Second ten prints and offsets'),
         ('fragment-native','Cut-first sensitivity')])
    return f'''<p>Two missing strips left convincing false matches in a series of Japanese prints. On ten more prints, sliding the edges up and down recovered 36 of 70 real joins, up from 25. The matcher accepted no wrong joins in that comparison.</p>
{choices('Try three ways to match shifted strips',panels)}
<h3>Why did the ends fit together?</h3>
<p>We cut each digital print into twelve vertical strips, numbered from zero, and removed strips 3 and 8. Pale outer margins looked alike. On two of the first ten prints, the strict matcher joined strip 11 to strip 0. It had wrapped the picture around on itself.</p>
<p>We checked each edge separately for an unusually flat tone. Rejecting matches that touched those edges stopped both errors, but left only 33 correct joins on shifted strips. Our target was 35 with no errors.</p>
<h3>What did the vertical search cost?</h3>
{table('Correct joins out of 70 on the second ten prints',['Method','Aligned','Shifted','Cut first, shifted'],rows)}
<p>The search passed by one join. It lost seven on aligned strips, recovered the exact displacement on only 26 of its 36 correct shifted joins and recovered none on Mariko. The stricter matcher already made zero errors in this pool without the edge filter.</p>
<details><summary>Methods, missing strips and sources</summary>
<p>Both groups used separate public-domain works from one series to make the wrong choices plausible. Each pool had 100 queries, with 70 real neighbors, 20 missing neighbors and 10 terminal edges. We removed four columns on each facing edge, then compared brightness down the edges without giving the matcher positions or object labels.</p>
<p>We shifted strips by up to three rows each. Search tried relative offsets from −6 to +6 on the middle 308 rows. Trim only used those rows at zero offset. A match had to beat the closest alternative in both directions by more than 20%. The flat-edge filter could reject it without offering a substitute.</p>
<p>Cut first is a post-hoc sensitivity on the same JPEGs. Cutting before resizing avoids interpolation across the cuts and changes the geometry. It adds no independent prints. None of these cuts reproduces an authentic tear or establishes a missing text.</p>
{evidence}</details>'''


def bits(item):
    raw = zlib.decompress(base64.b64decode(item['packed'],validate=True))
    if len(raw)!=32768:
        raise ValueError('grid length')
    return {i*8+j for i,b in enumerate(raw) if b for j in range(8) if b & (128>>j)}


def polar():
    d = load('robert-summer')
    maps = load('robert-reference-masks')['placements'][0]
    positive,inside = bits(maps['thresholds'][0]),bits(maps['inside'])
    common = set(range(512*512))
    for y in d['sources']:
        seen,twice,dates = set(),set(),{}
        for s in y['scenes']:
            dates.setdefault(s['time'][:10],set()).update(bits(s))
        for cells in dates.values():
            twice.update(seen & cells)
            seen.update(cells)
        common &= twice
    if (len(common),len(positive),len(common&inside),len(common&positive))!=(111,2735,47,0):
        raise ValueError('map counts changed')
    # Show only the fully covered rectangle. Every mark is centered at a
    # measured cell, with enlarged crosses for legibility.
    def coords(idx):
        return f'{idx%512+.5} {idx//512+.5}'
    blue = ''.join(f'M{coords(i)}h1' for i in sorted(positive))
    red = ''.join(f'M{coords(i)}m-2 0h4m-2 -2v4' for i in sorted(inside&common))
    r,c = divmod(min(inside),512)
    end,last = divmod(max(inside),512)
    svg = f'''<svg viewBox="{c} {r} {last-c+1} {end-r+1}" role="img" aria-label="North up. Within the map rectangle 2,735 reference cells and 47 repeat cells have no shared grid cell.">
<path d="{blue}" transform="translate(-.5 0)" stroke="#15536d" fill="none"/>
<path d="{red}" stroke="#aa3812" stroke-width="1.2" fill="none"/></svg>'''
    evidence = sources([('https://doi.org/10.7488/ds/7945','Gray et al. (2025), NDVI maps Robert Island, University of Edinburgh'),
        ('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0 license for the reference data'),
        ('https://sentiwiki.copernicus.eu/web/s2-processing','Copernicus scene classification'),
        ('https://registry.opendata.aws/sentinel-2-l2a-cogs/','Sentinel-2 data source')],
        [('robert-summer','Scene list and eligibility masks'),('robert-reference','Reference map receipt'),
         ('robert-reference-masks','Derived counts and packed masks'),('robert-classes','Wider catalog and scene classes')])
    return f'''<p>Our coverage rule selected 111 cells across three Antarctic summers. Only 47 lay fully inside a separate 2023 map. None of those 47 contained a sample above the map’s greenness threshold.</p>
<figure class="plot map"><div><div class="key"><span>↑ North</span><span>Blue · reference</span><span>+ Repeat</span></div>{svg}</div><figcaption><p class="total">0 shared cells</p>
<p><strong>Blue marks</strong> show the 2,735 cells with at least one sample above 0.2 on the reference map.</p>
<p><strong>Rust crosses</strong> show 47 of the 111 repeat cells. The other 64 fall outside the fully covered rectangle.</p>
<p>The rectangle spans 4.38 km east to west and 7.32 km north to south. Each cell spans 20 meters. Crosses are enlarged for visibility. The map shows the intersection of the two study areas near Alfatar Peninsula.</p></figcaption></figure>
<h3>How much depended on one day?</h3>
<p>Counting only February 1–28 gave no common cells. We widened the window to January through March and required two eligible dates in each of 2023, 2024 and 2025. We had set a minimum of 100 common cells.</p>
<figure class="plot"><p class="plot-title">Same cells across three summers</p>
{bar('All 79 dates','111',1)}{bar('Without 6 January 2023','37',37/111,True)}{bar('Require eligible neighbors too','6',6/111,True)}
<figcaption>Ten single-date removals took the count below 100. The last row uses all dates and requires all nine cells in a three-by-three square to qualify together.</figcaption></figure>
<h3>Clouds can hide the comparison</h3>
<p>The normalized difference vegetation index (NDVI) compares near-infrared and red light. We used the published WorldView-2 map from 6 February 2023 because it supplies a separate view of this site. The closest Sentinel-2 scene, one day earlier, labeled every one of those 2,735 cells as high-probability cloud.</p>
<p>An index above 0.2 does not identify vegetation. A missing map value tells us nothing about absence. This test measures coverage and gives no estimate of greening.</p>
<details><summary>Grid, exclusions and sources</summary>
<p>We counted Sentinel-2 cells labeled vegetation or unvegetated land. Snow, shadow, cloud, changing processing and different observation dates can all affect that classification. Of 262,144 cells on the original grid, 80,154 lay wholly inside the reference extent. We placed sample centers using the stored 1.6 m grid spacing of the nominal two-meter map.</p>
<p>Requiring ten high-index samples per cell left 2,107 cells and still zero repeat overlap. Four separate 20 m translations north, south, east and west also gave zero. These limited checks leave diagonal shifts, rotation and local distortion untested. A wider catalog search found one more scene on this tile, with no eligible cells.</p>
<p>Contains modified Copernicus Sentinel data (2023–2025). Reference cell counts and masks derived from Gray et al. (2025), University of Edinburgh, CC BY 4.0.</p>{evidence}</details>'''


def letters():
    original = load('papyrus-labels')['tests']
    masked = load('papyrus-interiors')['tests']
    subset, = [t for t in masked if t['object']==545446]
    scores = {s['object']:s for s in subset['scores']}
    names = ['Letter I','Letter II','Letter III','Letter IV','Letter V','Account VI','Account VII','Fragments']
    rows = []
    for name,item in zip(names,original):
        m = scores[item['object']]
        value = 'Too few' if m['ncc'] is None else f"{m['ncc']:.3f}"
        rows.append([name,f"{item['right_ncc']:.3f}",value,f"{m['pixels']:,}"])
    patches = next(t['controls'] for t in original if t['object']==545446)
    # Numbers give the 12 image-patch correlations on the fit side.
    tiles = ''.join(f'<span style="background:rgb(26 {65+int(60*v[-1])} 78)">{v[-1]:.2f}</span>'
                    for v in patches)
    sources_html = sources([('https://www.metmuseum.org/art/collection/search/'+str(n),label)
                 for n,label in [(545446,'Letter II'),(545449,'Letter V'),(545445,'Letter I control')]]
                 +[('https://www.metmuseum.org/hubs/open-access','Met Open Access')],
                 [('papyrus-labels','Original photo comparison'),('papyrus-interiors','Interior control results')])
    patch_values = ', '.join(f'{v[-1]:.2f}' for v in patches)
    return f'''<p>A Met photograph linked to Letter II has Letter V’s accession number in its filename. The right side of the photograph matched the catalog image of Letter II far more closely. The filename alone would have led us astray.</p>
<figure class="plot">
<p class="plot-title">Fit the left side. Compare the right.</p>
<div class="photo-fit"><div><div class="tiles" role="img" aria-label="Letter II left patches, in row order. {patch_values}">{tiles}</div><p>We used twelve patches on the left to line up the photographs. Their correlations ranged from 0.61 to 0.77 for Letter II.</p></div>
<div>{bar('Letter II','0.685',.685383)}{bar('Letter V','0.012',.011692,True)}
<p>Right-side correlation ranges from −1 to 1. A value of 1 means the brightness patterns vary together perfectly.</p></div></div>
<figcaption>Diagram of the measurements. We examined the images before choosing this comparison, so it was exploratory.</figcaption></figure>
<h3>What survived an interior mask?</h3>
<p>Writing, torn edges and backing can all contribute to a photographic match. We tried to exclude dark, high-contrast and edge pixels independently in each photo. For Letter II the correlation was still 0.481 over 2,674 eligible pixels. Only three of the seven other objects had enough pixels for a comparison.</p>
<p><strong>The positive control failed.</strong> We also compared two additional scans cataloged under Letter I with its primary image. Neither had any eligible pixels in common. The views may show different sides. We cannot attribute the signal to papyrus fibers or authenticate a sheet from these measurements.</p>
<details><summary>Methods and eight catalog records</summary>
{table('Right-side correlations with the disputed photograph',['Image','Original','Interior','Pixels kept'],rows)}
<p>We required 500 shared pixels after masking. Neighboring pixels are dependent. The alignment still used all left-side features. The original photo search used a common crop rule and twelve local matches to fit a transformation allowing translation, scaling, rotation and shear.</p>
<p>The reverse filename mismatch also exists on Letter V. We did not resolve that image’s origin or determine who named either file. For reconstruction work, repeated views of a single document could make a test deceptively easy.</p>{sources_html}</details>'''


def payments():
    d = load('dc-two-rows')
    def counts(label,key):
        a,b = d['comparisons'][label],d['diagnostics'][label]
        if key=='all':
            return a['repeated'],a['pairs']
        v = b
        for field in key.split('/'):
            v = v[field]
        return v['repeated'],v['n']
    def bars(key):
        s = ''
        for label,title in [('full','Full amount'),('half','Half amount')]:
            k,n = counts(label,key)
            s += bar(title,f'{k} of {n} · {100*k/n:.1f}%',k/n,label=='half')
        return s
    definitions = [('All pairs','all'),('Same ID','response/same'),('Different IDs','response/different'),
                   ('Dates in order','chronology/consistent'),('Both checks','both_checks')]
    rows = [(name,*[' / '.join(map(str,counts(label,key))) for label in ('full','half')])
            for name,key in definitions]
    panels = [(name,bars(k)+f'<p class="note">{note}</p>') for (name,k),note in zip(
        [definitions[4],definitions[2],definitions[0]],
        ['Different response IDs and neither payment dated before the order. Five of the 14 full pairs have incomplete voucher numbers.',
         'Different response IDs. One full pair and 57 half pairs in this view have an early payment date.',
         'All eligible pairs. Of 175 full pairs with repeated vouchers, 171 also share the response ID.'])]
    refs = sources([('https://vendorportal.dc.gov/dcpayments','DC payment portal and aggregation note'),
                    ('https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16','DC purchase orders'),
                    ('https://app.cfo.dc.gov/services/financial/vendor_info/vendor_services.shtm','DC finance office description of cancellation records')],
                   [('dc-two-rows','Aggregate checks and exclusions')])
    return f'''<p>When two rows each showed the full value of a purchase order, 175 of 188 pairs repeated a voucher number. Most also shared an ID in the export. Requiring different IDs and checking the dates leaves only 14 pairs, four with a repeated voucher.</p>
<p>A voucher records an amount due. The payment reference identifies the reported payment. A third field, the export’s response ID, has an uncertain meaning. The rows cannot tell us whether money cleared twice. In full pairs, each voucher equals the order total. In half pairs, each equals half that total.</p>
{choices('How often did a voucher number repeat?',panels)}
<h3>Why compare half payments?</h3>
<p>Two equal installments can add up to an order’s value. We used those pairs as a comparison because equal amounts alone can be ordinary. An installment and a replacement payment can follow very different accounting processes.</p>
{table('Pairs reusing a voucher / eligible order pairs',['Filter','Full amount','Half amount'],rows)}
<p>Eight full pairs and 57 half pairs had a payment dated before the archived order day. The dates may reflect order versions or reporting conventions. Same-day sequence is unknown. Among the 14 full pairs passing both checks, four reused a voucher, five had distinct vouchers and five lacked at least one number.</p>
<h3>What would settle the question?</h3>
<p>We would need cancellation, replacement, credit or settlement records connected to the same obligation. Neither separate payment references nor repeated vouchers establish double payment, loss or wrongdoing.</p>
<details><summary>Screening methods and sources for 889,324 rows</summary>
<p>We found 18,748 orders with exactly two rows. We required separate dates, matching agency and vendor labels within the pair, equal positive voucher amounts, distinct payment references and an unambiguous positive order amount from the 2022–25 snapshots. We excluded canceled orders and 391 pairs where a payment total differed from its voucher. One payment can cover several vouchers.</p>
<p>We compared Washington calendar days. The dates-only row retains pairs without a payment before the archived order date. The final row also requires different response IDs. Missing voucher numbers remain in the denominator. Agency and supplier labels cannot establish common ownership.</p>
<p>After also excluding previously screened cases and shared same-day payment references and requiring supplier and agency agreement across exports, six full pairs remained. One reused a voucher, two had distinct vouchers and three were incomplete. This small group cannot support a general rate. The local transaction snapshots are excluded from the public evidence.</p>{refs}</details>'''


def build():
    for (name,title),category,render,script in zip(TITLES.items(),CATEGORIES,
            (prints,polar,letters,payments),('fragment_borders','robert_reference','papyrus_labels','dc_two_rows')):
        related = ''.join(link(k+'.html',v) for k,v in TITLES.items() if name!=k)
        code = link(REPO+'scripts/'+script+'.py','Analysis code')
        report = link(REPO+'data/research/summer-fragment-results-2026-12-26.md','Research notes and protocols')
        group = METHOD_TESTS if name in ('print-recovery','robert-island') else ''
        yield DOCS/(name+'.html'),f'''<!doctype html>
<html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} — Science Sleuth</title>
<link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=3"><link rel="stylesheet" href="measurement.css">
</head><body><a class="skip" href="#main">Skip to investigation</a>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a></nav></details></header>
<main id="main" class="case measure"><p class="category">{category}</p>
<h2>{title}</h2>
{render()}
<p class="links">{report} · {code}</p>
<section class="related"><h3>Other investigations</h3>{related}</section>{group}</main>
<footer><a href="./">Science Sleuth</a><span>Site analysis · 26 December 2026</span></footer>
<script src="navigation.js?v=1"></script></body></html>
'''


if __name__=='__main__':
    for path,text in build():
        if '--check' in sys.argv:
            if path.read_text()!=text:
                raise SystemExit('Out of date '+path.name)
        else:
            path.write_text(text)

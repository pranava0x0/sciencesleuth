"""Render two standalone evidence pages from receipts, without a network."""
from base64 import b64decode
from collections import defaultdict
from struct import iter_unpack
import sys
import zlib

from summer_evidence_pages import DOCS, REPO, link, load, sources, table

TITLES = {
    'piranesi': 'Can a computer rejoin strips from Piranesi’s prison prints?',
    'island-dates': 'How much of Robert Island’s repeat coverage depends on one day?'
}


def strip_map(d):
    """Mark only accepted true joins. Rows are a grading diagram, never reconstructed pixels."""
    trial = d['uneven']
    results = trial['results']['search']
    seams = defaultdict(set)
    for a,b in results['accepted']:
        ends = []
        for edge in (a,b):
            obj,k,_,_,flip = trial['key'][edge//2]
            ends.append((obj,k,(edge%2)^flip))
        (p,i,x),(q,j,y) = sorted(ends)
        if (p,i+1,x,y)!=(q,j,1,0):
            raise ValueError('diagram would show a false join')
        seams[p].add(i)
    rows = ''
    for sheet in d['sources']:
        obj = sheet['object']
        name = sheet['title'].split(',')[0]
        title = link('https://www.metmuseum.org/art/collection/search/'+str(obj),name)
        hits = seams[obj]
        desc = ', '.join(f'{i} to {i+1}' for i in sorted(hits)) or 'none'
        bars = ''.join(f'<i class="{"gap" if n in (3,5) else "joined" if n in hits else ""}">{n}</i>'
                       for n in range(12))
        rows += f'<li><span>{title}</span><span class="cut" aria-hidden="true">{bars}</span><span>{len(hits)}/7<span class="spoken"> joins, {desc}</span></span></li>\n'
    return rows


def rankings(trial):
    # Recount before filtering. Compare the winner with the cheaper of the two runners-up.
    choices = [[] for _ in range(160)]
    costs = iter_unpack('<I',zlib.decompress(b64decode(trial['scores']['search']['data'])))
    for i,row in enumerate(choices):
        for j in range(i+1,160):
            if i//2!=j//2:
                cost, = next(costs)
                row.append((cost,j))
                choices[j].append((cost,i))
        row.sort()
    def edge(k):
        obj,index,_,_,turn = trial['key'][k//2]
        return (obj,index,(k%2)^turn)
    pairs = []
    for i,row in enumerate(choices):
        cost,j = row[0]
        rival = min(row[1][0],choices[j][1][0])
        if j<=i or choices[j][0][1]!=i or cost>=rival:
            continue
        a,b = sorted([edge(i),edge(j)])
        correct = a[0]==b[0] and (a[1]+1,a[2],b[2])==(b[1],1,0)
        pairs.append((100*(1-cost/rival),a,b,correct,[i,j] in trial['results']['search']['accepted']))
    return sorted(pairs,reverse=True)


def prints():
    d = load('etching-edges')
    names = {s['object']:s['title'].split(',')[0].removeprefix('The ') for s in d['sources']}
    def describe(edge):
        obj,n,side = edge
        return f'{names[obj]} {n} {"right" if side else "left"}'
    ranked = [(describe(a)+' / '+describe(b),f'{v:.2f}%', 'Kept' if kept else 'Missed' if ok else 'False')
              for v,a,b,ok,kept in rankings(d['uneven'])]
    counts = []
    for key,label in [('even','Even'),('uneven','Uneven')]:
        for cost,action in [('fixed','fixed'),('search','shifted')]:
            r = d[key]['results'][cost]
            counts.append((label+', '+action,f"{r['mutual_correct']} / {r['mutual']-r['mutual_correct']}",
                           f"{r['hits']} / {len(r['errors'])}",r['missed']))
    refs = sources([('https://www.metmuseum.org/hubs/open-access','Met Open Access policy'),
                    (REPO+'scripts/etching_edges.py','Strip preparation, matcher and grading code')],
                   [('etching-edges','All pair scores, grading keys and Met image receipts')])
    return f'''<p>Only <strong>4 of 56</strong> real joins survived our test on uneven strips. All four were correct. Six of the eight prints yielded nothing. We chose Giovanni Battista Piranesi’s <i>Imaginary Prisons</i> because the repeated arches, stairs and hatching give a wrong match a chance to look right.</p>
<figure class="exhibit"><h3>Where the four joins landed</h3>
<p>Each row follows one print from left to right. We removed strips 3 and 5. A dark bridge marks a recovered seam.</p>
<ul class="sheets">{strip_map(d)}</ul>
<figcaption>Grading diagram in original order. The program saw 80 shuffled pieces. Open a title to see the intact etching at The Metropolitan Museum of Art.</figcaption></figure>
<h3>Why did it miss 52 joins?</h3>
<p>First we asked each edge for its closest match. When two edges picked each other, they were right 31 times and wrong seven times. One mistake joined strips 2 and 4 of <i>The Drawbridge</i> across the missing strip. The other six paired different prints.</p>
<p>We required the match to beat the next choice by <strong>more than 20%</strong> at both ends. That eliminated all seven errors along with 27 good joins. The real seam between strips 6 and 7 of <i>The Drawbridge</i> missed by a fraction at 19.86%. Two outer edges from <i>The Pier with Chains</i> and <i>The Smoking Fire</i> reached 17.47% despite belonging to different sheets.</p>
<details><summary>Measurements for all 38 mutual choices</summary><p>Left and right refer to the upright print. The percentage shows the smaller advantage at the two ends. “Missed” means a real seam the rule rejected. “False” means a wrong proposal it rejected.</p>
{table('Uneven pieces with alignment search',['Edges','Lead','Result'],ranked)}</details>
<h3>Does sliding the edges help?</h3>
<p>On the uneven pieces it raised the number of correct joins from one to four. On the even pieces it cut the count in half. We set a target of at least 28 correct and no wrong joins in each condition with sliding. Both fell short.</p>
{table('Correct / wrong joins before and after filtering',['Pieces','Mutual','Kept','Missed'],counts)}
<details><summary>Methods, limits and sources for all 12,640 pairs per condition</summary>
<p>We recorded the plan locally before retrieving the test images. It has no independent timestamp. These eight public-domain prints from around 1749–50 differ from the previous 30 in catalog number, accession, image address and file hash. The two conditions share the same images. They are paired tests. Trimming and half-turns changed together, so this comparison cannot isolate their effects.</p>
<p>We cut each scan into twelve vertical strips before resizing, discarded two strips and cropped each side. The control kept pieces upright at 384 pixels high. For the harder test we trimmed the tops and bottoms independently and turned 34 pieces upside down. Heights ranged from 352 to 382 pixels.</p>
<p>The program compared grayscale differences along 300 rows in both directions, either centered or with shifts up to 16 rows. It compared every long edge to both edges of every other piece. Only 56 of 12,640 possibilities were real. We counted a join once, barred ties and edge reuse, and vetoed nearly uniform edges and closed loops. The last two checks removed no extra matches in the uneven sliding test.</p>
<p>These are simulated cuts with known answers. Half-turns do not test small tilts. Ragged tears, old repairs and unknown pieces from other collections remain untested.</p>{refs}</details>'''


def chart(result):
    rows = [('All dates',result['twice'])]
    for day,n in result['dates'].items():
        if n:
            month = 'Jan' if day[5:7]=='01' else 'Feb'
            rows.append((f'Omit {month} {int(day[-2:])}',result['without'][day]))
    return ''.join(f'<li><span>{label}</span><span class="rail" aria-hidden="true"><i style="width:{n/6:.3f}%"></i></span><b>{n}</b></li>' for label,n in rows)


def polar():
    base,extra = (load(name)['results'] for name in ('island-quality','island-adjacent'))
    rows = []
    for label,r in [('One zone',base),('Both zones',extra)]:
        for rule,unit in [('center','center'),('neighbors','3 × 3')]:
            t = r[rule]
            rows.append((label+', '+unit,t['once'],t['twice'],t['worst']))
    refs = sources([
        ('https://doi.org/10.7488/ds/7945','Gray and colleagues, Robert Island maps (2025), University of Edinburgh'),
        ('https://creativecommons.org/licenses/by/4.0/','Map license, CC BY 4.0'),
        ('https://sentiwiki.copernicus.eu/web/s2-processing','Copernicus scene classification'),
        ('https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands','US Geological Survey Landsat quality flags'),
        ('https://github.com/pranava0x0/sciencesleuth/blob/f96cd01a7c4456b0bac0dac4bc02a7278dce4505/data/research/robert-classes.json','2023 Sentinel class counts by scene (PR #30)'),
        (REPO+'data/research/island-quality-plan-2026-12-26.md','Second sensor plan'),
        (REPO+'scripts/island_holdout.py','Sentinel comparison code'),
        (REPO+'scripts/island_quality.py','Landsat comparison code')],
        [('robert-reference-masks','Reference placements'),('robert-summer','Earlier summer masks'),
         ('island-holdout','2026 Sentinel masks'),('island-quality','Landsat inventory and first zone'),
         ('island-adjacent','Additional zone and combined results')])
    return f'''<p>At 510 locations, all nine pixels passed the Landsat quality flags on at least two dates. Removing February 2 dropped <strong>449 of 510</strong> below that minimum. We tested whether satellite images could support a comparison of Antarctic summers on the same ground. Even our expanded search depended heavily on one day.</p>
<figure class="exhibit ice"><h3>Remove one satellite date</h3>
<p>How many of 2,735 mapped points still passed on two or more dates in January and February 2026? The vertical mark shows the minimum of 100.</p>
<ul class="omissions">{chart(extra['neighbors'])}</ul>
<figcaption>Exploratory expansion to both map zones. Each row starts over with all 23 dates. Only four supplied any points passing the nine-pixel test. Omitting any other date leaves 510.</figcaption></figure>
<h3>What happened on the original test?</h3>
<p>We started with Sentinel-2 over Robert Island in the South Shetland Islands. We used a 2023 map to choose the same 2,735 grid cells in both years. In January and February 2025, 713 cells qualified on at least two days. In the same months of 2026, <strong>none qualified even once</strong>. Cloud or cirrus labels accounted for 97.8% of the 46,495 checks.</p>
<p>We then tried Landsat. We required the center pixel and all eight neighbors to pass the quality flags together on at least two dates. At least 100 points had to keep that coverage after removing any one date. The original map zone yielded only 60 repeat points. Removing January 18 or February 27 left zero.</p>
<h3>Why add a second map zone?</h3>
<p>We initially used scenes in the island grid’s coordinate zone to avoid converting between grids. That excluded 15 of 31 scenes. After seeing the result, we converted the coordinates and included those scenes too. Repeat coverage rose from 2.2% to 18.6% of the points. Without February 2 it fell to 2.2% again.</p>
{table('Landsat points by number of dates passing the quality flags',['Test','1+','2+','Worst¹'],rows)}
<p class="key">¹ Fewest points still passing on two or more dates after removing one date. The center test ignores neighboring pixels.</p>
<p>In the expanded search, February 2 was the most consequential omission under both rules. Without it, <strong>61</strong> points still passed the planned nine-pixel test on two dates. Checking only the center left <strong>310</strong>, enough to clear the 100-point minimum under that alternative. The planned test failed. Neither test tells us whether vegetation grew or disappeared.</p>
<details><summary>Methods, uncertainty and sources for the two sensors</summary>
<p>We picked Robert Island because a separate WorldView-2 map covers part of it. We marked 20 meter cells containing at least one sample above 0.2 on the normalized difference vegetation index. The February 6, 2023 raster has 1.6 meter spacing. That spectral threshold alone cannot establish plant cover. This sample excludes much of the island.</p>
<p>The January 1 to February 28 comparison used 18 Sentinel dates in 2025 and 17 in 2026 on tile 21EUL. We combined land classes 4 and 5 by day. Four separate 20 meter cardinal shifts still gave zero repeat cells across years. There was no 2026 variation to distinguish sparsely and densely marked cells, even within 52 local blocks. Terrain, rock, processing changes and registration remain unresolved.</p>
<p><strong>Why stop adjusting the earlier mask?</strong> On this same tile, the earlier January–March 2023 archive covers 27 dates. Even counting Sentinel classes 2 and 7 alongside 4 and 5, just three of the 2,735 cells qualified on January 16 and one on February 19. None qualified on other dates. At most one cell could appear on both dates. The counts alone cannot tell us whether any did. No subset of these four classes can reach 100 repeat cells here.</p>
<p>We wrote the Landsat plan after seeing the Sentinel result and before reading Landsat quality pixels. The local plans have no independent timestamp. The first 16 scenes used zone 21. The later check added zone 20. We used Landsat 8 and 9 Collection 2 Tier 2 scenes, whose geographic alignment is uncertain. We counted each date only once. On February 2 the center test counted 2,273 points in just 1,129 distinct 30 meter pixels. Nearby points share measurements.</p>
<p>For the Landsat pixel quality band (QA_PIXEL), we checked only the lowest eight bits. We required the clear flag (bit 6) and rejected fill, dilated cloud and water (bits 0, 1 and 7) plus high-confidence cirrus, cloud, cloud shadow and snow (bits 2–5). We did not screen the upper confidence bits (8–15). These rules differ from Sentinel’s. Flags can be wrong. The omission check measures dependence on dates and gives no statistical confidence interval.</p>
<p>Contains modified Copernicus Sentinel data (2023, 2025–2026). Landsat data courtesy of the US Geological Survey. We converted the map by Gray and colleagues to cell counts and masks under the license below.</p>{refs}</details>'''


def build():
    for (name,title),category,render,previous in zip(TITLES.items(),
            ['Documents · Print reconstruction','Environment · Antarctica'],[prints,polar],
            [('print-recovery','Earlier strip tests'),('robert-island','Earlier Robert Island summers')]):
        plan = link(REPO+'data/research/etching-island-plan-2026-12-26.md','Original test plan')
        notes = link(REPO+'data/research/etching-island-results-2026-12-26.md','Results and replay instructions')
        yield DOCS/(name+'.html'),f'''<!doctype html>
<html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} — Science Sleuth</title>
<link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=3"><link rel="stylesheet" href="holdouts.css">
</head><body><a class="skip" href="#main">Skip to investigation</a>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a></nav></details></header>
<main id="main" class="case holdout"><p class="category">{category}</p>
<h2>{title}</h2>
{render()}
<p>{plan} · {notes}</p>
<section class="related"><h3>Related investigation</h3>{link(previous[0]+'.html',previous[1])}</section><section class="related"><h3>Method tests</h3><a href="method-tests.html">See all method tests</a></section></main>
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

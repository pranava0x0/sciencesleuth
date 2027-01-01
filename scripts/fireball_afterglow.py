"""Page on the glow some fireballs leave in weather satellite heat pictures (standard library only).

  python3 scripts/fireball_afterglow.py          # rebuild the page, picture and data file
  python3 scripts/fireball_afterglow.py --check  # exit 1 if they are out of date

Input: looks.csv and cases.json from scripts/fireball_afterglow_measure.py, dust.json from
scripts/fireball_afterglow_dust.py, reports.csv (other people's reports, collected by hand) and
land.json (Natural Earth 1:110m land outlines, public domain, rounded to half a degree).
"""
import csv
import json
import sys
from html import escape

from fireballs_in_flight import DOCS, ROOT, png

EVIDENCE = ROOT / 'data/evidence/fireball-afterglow'
RULE, CHANCE = 7, .005   # the rule fixed before the pictures were opened
CLEAR = 20               # set afterward: above every comparison picture of the "after" test
CASES = (('2026-03-17', '17 March 2026, Ohio'), ('2025-06-22', '22 June 2025, near Fiji'),
         ('2022-01-28', '28 January 2022, Peru'), ('2025-09-28', '28 September 2025, eastern Pacific'))
BAND = {'10': '7.3', '11': '8.4', '12': '9.6', '13': '10.3', '14': '11.2', '15': '12.3'}


def load():
    with open(EVIDENCE / 'looks.csv', newline='') as f:
        rows = list(csv.DictReader(f))
    passed = lambda r, which: r[f'{which}_score'] and float(r[f'{which}_score']) >= RULE and float(r[f'{which}_chance']) <= CHANCE
    summary = {}
    for test in ('after', 'during'):
        chosen = [r for r in rows if r['test'] == test]
        beside = [(r, w) for r in chosen for w in ('before', 'next') if r[f'{w}_score']]
        summary[test] = dict(
            pictures=len(chosen), us_sector=sum(r['picture'] == 'US sector' for r in chosen), scored=sum(bool(r['event_score']) for r in chosen), fireballs=len({r['time_utc'] for r in chosen}),
            ohio_score=next((r['event_score'] for r in chosen if r['time_utc'][:10] == '2026-03-17'), None),
            passed=[{k: r[k] for k in ('time_utc', 'satellite', 'seconds_after', 'event_score')} for r in chosen if passed(r, 'event')],
            comparison_pictures=len(beside), comparison_passed=sum(bool(passed(r, w)) for r, w in beside),
            comparison_highest_passing_score=max([float(r[f'{w}_score']) for r, w in beside if passed(r, w)], default=0))
    return summary, json.loads((EVIDENCE / 'cases.json').read_text())


def chart(cases, phone=False, shown=CASES):
    size, gap = (104, 10) if phone else (200, 16)
    body, y = [], 0
    for key, title in shown:
        case = cases[key]
        y += 24
        body.append(f'<text x="0" y="{y - 7}" font-size="{13 if phone else 17}" font-weight="600">{title}</text>')
        after = f"{float(case['seconds_after']):.0f} s after"
        minutes = 5 if case['picture'] == 'US sector' else 10
        for n, (label, values) in enumerate(zip((f'{minutes} min earlier', after, f'{minutes} min later'), case['noise_ratio'])):
            x = n * (size + gap)
            body.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{"#eee" if values is None else "#000"}"/>')
            if values is None:
                body.append(f'<text x="{x + size / 2}" y="{y + size / 2}" font-size="12" text-anchor="middle" fill="#444">No picture</text>')
            else:
                shades = [round(255 * min(1, max(0, (v + 4) / 24))) for line in values for v in line]
                body.append(f'<image x="{x}" y="{y}" width="{size}" height="{size}" preserveAspectRatio="none" image-rendering="pixelated" href="{png(shades, len(values[0]))}"/>')
            if 'nasa_path' in case and n == 1:
                # corner is the middle of the first pixel; the picture is 31 pixels of 56 microradians
                place = lambda p: (x + (p[0] - case['corner_microradians'][0] + 28) / 56 / 31 * size, y + (case['corner_microradians'][1] - p[1] + 28) / 56 / 31 * size)
                (ax, ay), (bx, by) = map(place, case['nasa_path']['ends_in_view_microradians'])
                off = 5 if phone else 9   # drawn beside the glow so it does not hide it
                body.append(f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{x} {y} {size} {size}"><path d="M{ax + off:.1f} {ay:.1f}L{bx + off:.1f} {by:.1f}" stroke="#ff9d2e" stroke-width="2" fill="none"/></svg>')
            body.append(f'<text x="{x}" y="{y + size + 15}" font-size="12">{label}</text>')
        y += size + 32
    width = 3 * size + 2 * gap
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {y - 10}" width="{width}" height="{y - 10}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" fill="#222">'
            '<rect width="100%" height="100%" fill="#fff"/>' + '\n'.join(body) + '</svg>\n')


def later_chart(dust, phone=False):
    size, gap, body, across = 150, 12, [], 2 if phone else 5
    for n, look in enumerate(dust['later']):
        x, y = n % across * (size + gap), n // across * (size + 34)
        values = look['noise_ratio']
        shades = [round(255 * min(1, max(0, (v + 3) / 11))) for line in values for v in line]
        body.append(f'<image x="{x}" y="{y}" width="{size}" height="{size}" preserveAspectRatio="none" image-rendering="pixelated" href="{png(shades, 31)}"/>')
        if n:
            row, column = look['spot']
            body.append(f'<circle cx="{x + (column + .5) / 31 * size:.1f}" cy="{y + (row + .5) / 31 * size:.1f}" r="14" stroke="#ff9d2e" stroke-width="2" fill="none"/>')
        body.append(f'<text x="{x}" y="{y + size + 15}" font-size="12">{look["seconds_after"]} s, {look["satellite"].replace("goes", "GOES-")}</text>')
    width, height = across * (size + gap) - gap, -(-len(dust['later']) // across) * (size + 34) - 10
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" fill="#222">'
            '<rect width="100%" height="100%" fill="#fff"/>' + '\n'.join(body) + '</svg>\n')


def reports():
    with open(EVIDENCE / 'reports.csv', newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def world(rows, phone=False):
    """Equirectangular map from 80 north to 80 south; numbers match the table."""
    width = 360 if phone else 960
    scale, dot, font = width / 360, 8 if phone else 12, 10 if phone else 14
    place = lambda lon, lat: ((lon + 180) * scale, (80 - lat) * scale)
    land = ''
    for ring in json.loads((EVIDENCE / 'land.json').read_text()):
        points = [place(x, max(-80, min(80, y))) for x, y in zip(ring[::2], ring[1::2])]
        land += 'M' + 'L'.join(f'{x:.0f} {y:.0f}' for x, y in points) + 'Z'
    body = [f'<path d="{land}" fill="#dcdcd6"/>']
    for n, row in enumerate(rows, 1):
        x, y = place(float(row['longitude']), float(row['latitude']))
        x = min(width - dot - 1, max(dot + 1, x))
        body.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{dot}" fill="{"#b34700" if row["ours"] == "yes" else "#1f4e79"}" stroke="#fff" stroke-width="1.5"/>'
                    f'<text x="{x:.0f}" y="{y + font * .36:.0f}" font-size="{font}" font-weight="600" text-anchor="middle" fill="#fff">{n}</text>')
    height = round(160 * scale)
    key = [('#b34700', 'Glow found on this page'), ('#1f4e79', 'Dust reported by others')]
    for n, (color, label) in enumerate(key):
        x = 8 + n * (175 if phone else 230)
        body.append(f'<circle cx="{x}" cy="{height + 18}" r="6" fill="{color}"/><text x="{x + 11}" y="{height + 22}" font-size="{12 if phone else 14}">{label}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height + 32}" width="{width}" height="{height + 32}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" fill="#222">'
            '<rect width="100%" height="100%" fill="#fff"/>' + '\n'.join(body) + '</svg>\n')


def page(summary, cases, dust, seen):
    after, during = summary['after'], summary['during']
    clear = [r for r in after['passed'] if float(r['event_score']) >= CLEAR]
    weak = [r for r in after['passed'] if float(r['event_score']) < CLEAR]
    words = {2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six'}
    ohio, path, fiji = cases['2026-03-17'], cases['2026-03-17']['nasa_path'], cases['2025-06-22']
    seconds = sorted(round(float(r['seconds_after'])) for r in clear)
    scores = sorted(round(float(r['event_score'])) for r in clear)
    assert len(clear) == 3
    misfit, wind = dust['misfit'], dust['forecast_wind_east_m_s']
    gone, west = dust['later'][1:4], dust['later'][4]
    assert all(g['share_of_other_places_as_bright'] == 0 for g in gone[:2])
    warm = [f(v for k, v in misfit['broad_by_temperature'].items() if int(k) >= 350) for f in (min, max)]
    sector, full, ohio_again = during['us_sector'], during['pictures'] - during['us_sector'], float(during['ohio_score'])
    table = ''.join(f"<tr><td>{title}</td><td>{cases[k]['satellite'].replace('goes', 'GOES-').replace('himawari', 'Himawari-')}</td><td>{float(cases[k]['seconds_after']):.0f}</td><td>{cases[k]['pixels']}</td><td>{float(cases[k]['event_score']):.0f}</td></tr>" for k, title in CASES)
    colors = ''.join(f"<tr><td>{BAND[b]} µm</td>" + ''.join(("<td>{:.2f} ± {:.2f}</td>".format(*cases[k]['spectrum'][b]) if b in cases[k]['spectrum'] else '<td>No picture</td>') for k, _ in CASES) + '</tr>' for b in BAND)
    months = 'January February March April May June July August September October November December'.split()
    day = lambda t: f"{int(t[8:10])} {months[int(t[5:7]) - 1]} {t[:4]}"
    link = lambda r: f'<a href="{escape(r["source"])}">{escape(r["source_name"])}</a>' if r['source'] else 'Not found'
    seen_table = ''.join(f"<tr><td>{n}. {day(r['date'])}, {escape(r['place'])}</td><td>{escape(r['seen_by'])}</td><td>{escape(r['dust'])}</td><td>{link(r)}</td></tr>" for n, r in enumerate(seen, 1))
    weak_text = ' and '.join(f"{day(r['time_utc'])} (score {float(r['event_score']):.0f})" for r in weak)
    return f'''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Do fireballs leave a warm trail that satellites can see? — Science Sleuth</title><link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="navigation.css?v=3"><style>.case p{{max-width:780px}}.case .table-wrap{{margin:18px 0}}.case .table-wrap td{{min-width:80px}}</style></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="./?category=spending">Spending</a><a href="./?category=science">Science</a><a href="./?category=documents">Documents</a></nav></details></header><main class="case"><p class="category">Space · Satellite pictures</p>
<h2>Do fireballs leave a warm trail that satellites can see?</h2>
<p><strong>Yes, some do.</strong> Weather satellites recorded a heat glow at the places of four fireballs, {float(cases['2025-09-28']['seconds_after']):.0f} to {seconds[2]} seconds after they burned up. Three come from our main check and one from a second check. Over Ohio in March 2026 the glow is a streak that follows the path NASA measured with ground cameras. The colors of that streak point to warm dust from the rock. A faint trace seems to remain five to ten minutes later, moving east at about the speed of the wind. We found no earlier report of these glows.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/fireball-afterglow-mobile.svg"><img src="assets/fireball-afterglow.svg" alt="Four rows of satellite heat pictures, one row per fireball. The middle picture of each row has a bright streak or spot that is missing from the earlier picture. The later picture is missing for the Fiji fireball; in the others the streak or spot is gone, apart from a faint dot over Ohio. In the Ohio row the streak runs beside a line marking the path NASA measured."></picture><figcaption>Heat pictures at a wavelength of 9.6 µm, with clouds and ground removed. Each square is about 65 km wide where the satellite looks straight down, and wider elsewhere. The orange line is NASA’s camera path for the Ohio fireball, moved slightly to the right so the glow stays visible.</figcaption></figure>
<h3>The challenge</h3>
<p>A fireball is a piece of space rock that burns up in the air. The flash lasts seconds, and what it leaves behind is hard to study because nobody knows where the next one will fall. Weather satellites take heat pictures of half the Earth every ten minutes, but clouds and warm ground hide anything faint.</p>
<h3>The goal</h3>
<p>Check whether the air or dust along a fireball’s path stays warm long enough for a satellite to see it.</p>
<h3>The approach</h3>
<p>While studying <a href="fireballs-in-flight.html">fireballs that satellites photographed in flight</a>, we noticed that several looked unusually bright at 9.6 µm, a wavelength where ozone gives off heat. So we looked at what happens afterward. We took NASA’s list of fireballs and found the pictures taken 3 to 150 seconds after one, leaving out satellites that saw the place at a very low angle: {after['pictures']} pictures of {after['fireballs']} fireballs. In each we used the other heat colors to predict the 9.6 µm picture, which removes clouds and ground, and looked for anything left over near the listed place.</p>
<p>We wrote down the rule for a detection before opening the pictures. We then applied the same rule to the pictures taken just before and after, where there should be nothing.</p>
<h3>The results</h3>
<p>In the main check, three fireballs stand out clearly, with scores of {scores[0]}, {scores[1]} and {scores[2]} times the background noise. No comparison picture in this check that passed the rule scored above {after['comparison_highest_passing_score']:.0f}. Two more passed only weakly, {weak_text}, and we do not count them. The first barely passed, and the second sits on a cloud feature. {after['comparison_passed']} of {after['comparison_pictures']} comparison pictures also passed, so a weak pass means little. Two of those belong to our own cases. The Ohio picture five minutes later has a faint dot a few pixels from the streak (score {float(ohio['next_score']):.0f}), which we take to be a last trace of the glow (see below). The Fiji picture ten minutes earlier has a spot of cloud texture (score {float(fiji['before_score']):.0f}). The Fiji picture taken ten minutes later is missing from the archive, so that case was compared on one side only.</p>
<p>The Ohio streak is the best evidence. It covers {path['pixels']} pixels, and every one lies within {path['farthest_from_path_pixels']} pixels of the path <a href="https://fireballs.ndc.nasa.gov/skyfalls/events/20260317-125642">NASA worked out from ground cameras</a>, continued in a straight line. The matching heights run from about {path['height_km'][1]} down to {path['height_km'][0]} km. Heights below 49 km, where NASA’s path ends, are our extension of it. More than half of the glow is there.</p>
<div class="table-wrap"><table><thead><tr><th>Fireball</th><th>Satellite</th><th>Seconds after</th><th>Glowing pixels</th><th>Times the noise</th></tr></thead><tbody>{table}</tbody></table></div>
<p>The fourth fireball, over the eastern Pacific, comes from a second check. We checked {during['pictures']} pictures of mostly smaller fireballs on <a href="https://neo-bolide.ndc.nasa.gov/">NASA’s lightning-detector list</a>, taken between 3 seconds before and 20 seconds after the flash. {words[len(during['passed'])].capitalize()} passed the rule, against {words[during['comparison_passed']]} of {during['comparison_pictures']} comparison pictures. The one shown is new and clear. The others are a fireball already known from our earlier work, one more caught at the moment of its flash, and {words[len(during['passed']) - 3]} too weak to count. One comparison picture scored {during['comparison_highest_passing_score']:.0f}, almost as high as the Peru fireball. It is the sharp edge of a storm cloud near Jamaica, so a high score alone is not proof. The Peru spot has other support: a second satellite shows it faintly in line with the first.</p>
<h3>What is glowing?</h3>
<p><strong>Most likely rock dust.</strong> We first thought it was ozone, because the glow is brightest at 9.6 µm. The Ohio streak argues against that. It also seems to show at 8.4 and 10.3 µm, where ozone gives off little heat, though clouds blur each of those colors on its own. We compared nine heat colors with three kinds of source. A broad glow centered near {misfit['center']} µm, which is how fine rock dust shines, misses the measurements by a score of {misfit['broad']}. Ozone alone misses by {misfit['ozone']}, and a plain hot surface by {misfit['grey']}. A good fit would score about {misfit['measurements_minus_free_values']}, so none of these simple models is fully right. Adding ozone to the dust does not improve the score.</p>
<p>The fit is slightly better for dust warmer than the air around it, which was about {dust['air_kelvin'] - 273} °C. The colors cannot say how warm. For the other fireballs, clouds hide too much to tell what glows.</p>
<h3>What happens to it afterward?</h3>
<p>Over Ohio a faint spot shows in the next three pictures from the same satellite, {gone[0]['seconds_after']}, {gone[1]['seconds_after']} and {gone[2]['seconds_after']} seconds after the fireball. It is about a tenth as bright as at 11 seconds. We looked for it where the wind should have carried the streak. In the first two, no other place in the picture is as bright. In the third, about 1 place in {1 / gone[2]['share_of_other_places_as_bright']:.0f} is.</p>
<p>The spot moved {gone[0]['moved_east_km']:.0f}, {gone[1]['moved_east_km']:.0f} and {gone[2]['moved_east_km']:.0f} km east. That gives {gone[0]['meters_per_second']} ± {gone[0]['plus_or_minus']}, {gone[1]['meters_per_second']} ± {gone[1]['plus_or_minus']} and {gone[2]['meters_per_second']} ± {gone[2]['plus_or_minus']} meters per second. The US weather model has the wind at that height blowing east at {min(wind.values())} to {max(wind.values())} meters per second.</p>
<p>A second satellite, GOES-18, also shows a spot at {west['seconds_after']} seconds. But it sits about {west['pixels_east_if_carried'] - west['pixels_east_of_still_streak']:.0f} pixels west of where the wind should have put it. We cannot explain that. It supports a glow that lasted, not the drift.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/fireball-afterglow-later-mobile.svg"><img src="assets/fireball-afterglow-later.svg" alt="Five satellite pictures of the same place in Ohio. The first shows the bright streak 11 seconds after the fireball. The next four, about five and ten minutes after, each show one faint spot, circled."></picture><figcaption>Ohio, from 11 seconds to ten minutes after the fireball. The circles mark the spot in each later picture. The last picture is from a second satellite far to the west, so the view is squashed.</figcaption></figure>
<p>This fits a simple story. The rock turned partly to dust, the dust cooled to the temperature of the air within minutes, and the wind carried it off. It stays faintly visible because the air at 48 km is warmer than the cloud tops below. At air temperature, the five-minute spots need about {dust['tons_of_dust_at_air_temperature'][0]} tons of fine dust. NASA put the rock at about 7 tons. That estimate depends on the size of the dust grains, which we do not know, and could be wrong several times over.</p>
<h3>Who else saw these fireballs?</h3>
<p><strong>People on the ground in Ohio saw a trail too.</strong> Witnesses in ten US states, Washington DC and Ontario reported the fireball to the American Meteor Society. We opened ten of those reports, the ones a web search turned up, and five describe a trail, one of them from a video. A witness in North Olmsted wrote of a <a href="https://amsmeteors.org/members/imo_view/report/414377">“Smoke trail that eventually drifted and faded out”</a>. A driver near Cincinnati <a href="https://amsmeteors.org/members/imo_view/report/414369">photographed it</a> and said it lasted more than a minute. That fits the dust we think the satellite saw. <a href="https://planetarypat.com/meteorite-falls/wadsworth-2026/">Three weather radars</a> caught falling pieces, and searchers found about <a href="https://ortonmuseum.osu.edu/news/wadsworth-meteorite">1.7 kg of meteorites</a>, now named Wadsworth.</p>
<p>In Peru, phones and a hotel camera in Iquitos recorded a white or bluish flash just after midnight, which matches the time on NASA’s list. For the other two, over the sea at night, we found no witnesses.</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/fireball-afterglow-world-mobile.svg"><img src="assets/fireball-afterglow-world.svg" alt="World map with ten numbered dots, listed in the table below. Four mark the fireballs on this page: Peru, Fiji, the eastern Pacific and Ohio. Six mark fireballs whose dust others reported: Yukon, Antarctica, Sudan, Chelyabinsk, the Bering Sea and Qinghai."></picture><figcaption>The four fireballs on this page and six whose dust other people recorded. Numbers match the table, oldest first. The six are the best-known cases we found, not a full list. Outlines: Natural Earth.</figcaption></figure>
<div class="table-wrap"><table><thead><tr><th>Fireball</th><th>Who or what saw it</th><th>What was seen of the dust</th><th>Source</th></tr></thead><tbody>{seen_table}</tbody></table></div>
<p>These cases fit one simple story. Fresh dust glows for seconds, cools within minutes, and drifts with the wind. After a very large fireball it can circle the Earth.</p>
<h3>What is new and what is not</h3>
<p>Satellites have seen heat from fireballs before. A <a href="https://www.aanda.org/10.1051/0004-6361/200912639">2009 study</a> found the asteroid 2008 TC3 over Sudan in European satellite heat pictures, and saw its fresh hot dust glow near this color. So warm dust after a fireball is a known effect. Following the dust as it drifts is not new either: others did it over Antarctica, Sudan and the Bering Sea. The University of Wisconsin’s satellite blog <a href="https://cimss.ssec.wisc.edu/satellite-blog/archives/42759">noted a 2021 meteor that was hot at 9.6 µm</a>. What we add is the glow after these four fireballs, and for Ohio the match with a measured path and the drift. We searched the web, research papers, GitHub, the SkyDex list of findings and X, signed in. Google Scholar was not available, and we did not search conference abstracts directly.</p>
<h3>What this does not show</h3>
<p>The colors suggest dust but do not prove it, and we have no sample or lab measurement. The later spots are faint, and the second AI model’s stricter test rated the five-minute spot borderline in GOES-19 and the ten-minute one unproven. The two satellites disagree on the spot’s place by roughly 10 km. We cannot give a fade rate for the other fireballs. Only the Peru fireball was seen by two satellites, 29 and 55 seconds after, and they view it from different angles with different sharpness. Most fireballs we checked showed nothing, often because of clouds, distance or a late picture. Times for US satellites are good to about a second. This analysis was done with AI tools. A second AI model repeated the main cases with its own code. It confirmed the glows, rejected our ozone explanation, and found the five-minute trace without being told about it. No meteor scientist has reviewed it.</p>
<details><summary>Brightness in each heat color</summary><p>Extra light averaged over the glowing pixels, in milliwatts per square meter, steradian and inverse centimeter. The ± value is the scatter of the same shape placed elsewhere in the picture. The pixels were chosen at 9.6 µm, which favors that color a little.</p><div class="table-wrap"><table><thead><tr><th>Color</th>{''.join(f'<th>{title}</th>' for _, title in CASES)}</tr></thead><tbody>{colors}</tbody></table></div></details>
<details><summary>How a detection was defined</summary><p>For each picture we fit the 9.6 µm band as a mix of six other heat bands (6.2, 7.3, 8.4, 10.3, 11.2 and 12.3 µm), subtract the fit and any slow change, and divide by the noise. We subtract the brighter of the pictures before and after (or the only one available), then take the highest value within about 30 km of the listed place (20 km for the lightning-detector list). A detection needs a value of at least {RULE} that is matched at no more than 0.5 percent of 400 other places in the same picture.</p><p>We used full-disk pictures from GOES-16 to 19 and Himawari-8 and 9, and the US-sector pictures from GOES, where the satellite stood within 75 degrees of overhead. The comparison pictures got a slightly easier test, because each was compared with only one neighbor instead of two. So the comparison passes, if anything, overstate how often the rule fails.</p><p>The lightning-detector pictures are not a complete set. The {full} full-disk ones come from <a href="fireballs-in-flight.html">our earlier study</a>, which looked for pictures within a few seconds of the flash. The {sector} US-sector ones cover 2 seconds before to 20 seconds after. NASA’s list was read in a browser on 24 and 30 December 2026. Our repository has the chosen pairs but not a script that picks them.</p><p>The Ohio fireball is also in the lightning-detector check. There it scored {ohio_again:.0f} but did not pass, because that list puts the flash about 70 km farther north and the long streak itself supplied some of the “other places”. The rule can miss long trails.</p><p>We changed one thing after seeing the first scores. The other places had included the tested place itself, so no result could ever pass. We removed that overlap for every picture, including the comparison ones. We chose the cutoff of {CLEAR} for a clear case after seeing these pictures. For an independent check we will keep that cutoff and the same comparison rule for new fireballs from 2 January through 31 December 2027. No results from that check are available yet.</p><p>Our first version of the lightning-detector check paired 50 fireballs with pictures taken about 40 seconds too early. We replaced them with the {sector} US-sector pictures. That added no clear case.</p></details>
<details><summary>How we compared the colors</summary><p>We measured the extra light over the Ohio streak in nine bands from 6.2 to 13.3 µm. Clouds blur several bands at once, so we measured that shared noise by moving the streak’s shape to 1,500 other places. The misfit scores are chi-square values that allow for it. The dust model is a single smooth bump with free center, width, amount and temperature; the best has a width of {misfit['width']} µm. The streak’s values here differ a little from the table above, because this fit uses more pictures as the comparison. Dust at air temperature (264 kelvin) scores {misfit['broad_by_temperature']['264']}. Every temperature from 350 to 3,000 kelvin scores {warm[0]} to {warm[1]}. The dust mass assumes that a kilogram of fine silicate dust blocks about 270 square meters of light at the peak. Winds are from the NOAA GFS model, 17 March 2026, 12:00 UTC run.</p></details>
<details><summary>Data and code</summary><p>Pictures: NOAA’s public archives of <a href="https://registry.opendata.aws/noaa-goes/">GOES-16 to 19</a> and <a href="https://registry.opendata.aws/noaa-himawari/">Himawari-8 and 9</a>. Fireball list: <a href="https://cneos.jpl.nasa.gov/fireballs/">NASA Jet Propulsion Laboratory</a>, copy of 18 December 2026.</p><p><a href="data/fireball-afterglow.json" download>Summary and measurements (JSON)</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/data/evidence/fireball-afterglow/looks.csv">Every picture checked (CSV)</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/fireball_afterglow_measure.py">Measuring script</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/fireball_afterglow_dust.py">Dust script</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/fireball_afterglow.py">Page script</a></p></details>
<p><a href="./">← All investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data retrieved 30 December 2026</span></footer><script src="navigation.js?v=3"></script></body></html>
'''


def outputs():
    summary, cases = load()
    dust = json.loads((EVIDENCE / 'dust.json').read_text())
    small = {k: {n: v for n, v in c.items() if n not in ('noise_ratio', 'radiance_9_6')} for k, c in cases.items()}
    seen = reports()
    return {DOCS / 'data/fireball-afterglow.json': json.dumps(dict(summary=summary, cases=small, ohio_dust=dict(dust, later=[{k: v for k, v in x.items() if k != 'noise_ratio'} for x in dust['later']]), reports=seen), indent=1) + '\n',
            DOCS / 'assets/fireball-afterglow.svg': chart(cases),
            DOCS / 'assets/fireball-afterglow-mobile.svg': chart(cases, phone=True),
            DOCS / 'assets/fireball-afterglow-card.svg': chart(cases, shown=CASES[:1]),
            DOCS / 'assets/fireball-afterglow-later.svg': later_chart(dust),
            DOCS / 'assets/fireball-afterglow-later-mobile.svg': later_chart(dust, phone=True),
            DOCS / 'fireball-afterglow.html': page(summary, cases, dust, seen),
            DOCS / 'assets/fireball-afterglow-world.svg': world(seen),
            DOCS / 'assets/fireball-afterglow-world-mobile.svg': world(seen, phone=True)}


def main(check=False):
    current = True
    for path, text in outputs().items():
        if check:
            same = path.exists() and path.read_text(encoding='utf-8') == text
            current &= same
            if not same:
                print('Out of date:', path.relative_to(ROOT))
        else:
            path.write_text(text, encoding='utf-8')
    return current


if __name__ == '__main__':
    sys.exit(0 if main(check='--check' in sys.argv) else 1)

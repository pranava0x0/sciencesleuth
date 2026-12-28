"""Independent geometry and provenance checks. Run python3 -B scripts/test_cape_bird.py."""
import copy
import math
import re
import unittest

import cape_bird as c


def vector(start,end):
    # Independent spherical solution, using chord and local tangent plane.
    def xyz(p):
        lat,lon = map(math.radians,p)
        return math.cos(lat)*math.cos(lon),math.cos(lat)*math.sin(lon),math.sin(lat)
    a,b = xyz(start),xyz(end)
    lat,lon = map(math.radians,start)
    up = (-math.sin(lat)*math.cos(lon),-math.sin(lat)*math.sin(lon),math.cos(lat))
    east = (-math.sin(lon),math.cos(lon),0)
    az = math.atan2(sum(x*y for x,y in zip(b,east)),sum(x*y for x,y in zip(b,up)))
    return 2*6371.0088*math.asin(math.dist(a,b)/2), math.degrees(az)%360


class Bird(unittest.TestCase):
    def setUp(self):
        self.d = c.verify()
        self.points = {k:c.point(v) for k,v in self.d['points'].items()}
        self.result = self.d['results']
        self.page = (c.ROOT/'docs/cape-bird.html').read_text()

    def test_printed_rows(self):
        self.assertEqual(self.d['points'],dict(head56=[76,9,168,20],head89=[76,8,168,20],
             headNZ=[76,8,168,20],headUS=[76,8,168,20],cape56=[77,8,165,35],
             beaufort56=[76,55,167,5],franklin56=[76,7,168,20],
             cape81=[77,10,166,41],mount81=[77,17,166,43],
             mount56=[77,15,166,45],cape89=[77,10,166,41],mount89=[77,17,166,43],
             capeNZ=[77,10,166,41],capeUS=[77,10,166,41]))
        self.assertIn('printed page 61',self.page)
        self.assertIn('printed page 12',self.page)
        self.assertNotIn('printed page 60',self.page)
        for key in ('head56','head89','cape56','cape89','headNZ','capeNZ'):
            self.assertIn(self.d['locators'][key],self.page)

    def test_locked_boundaries(self):
        for km in (6,10):
            self.assertEqual(c.decision(km,135,2.999),dict(target=True,control=True))
        for deg in (90,180):
            self.assertEqual(c.decision(8,deg,3),dict(target=False,control=False))
        self.assertFalse(c.decision(10.01,135,0)['target'])
        self.assertFalse(c.decision(5.99,135,0)['target'])
        self.assertEqual(self.result['original'],dict(target=False,control=False))

    def test_1981_scan_and_chronology(self):
        source = self.d['sources']['1981']
        title,entry = source['title_image'],source['entries_image']
        self.assertEqual((entry['printed_page'],entry['column'],entry['entries']),
                         (76,'right',['Bird, Cape','Bird, Mount']))
        self.assertEqual((title['bytes'],entry['bytes']),(332703,1077462))
        self.assertIn('NSF 81-5',source['title'])
        for image,leaf in [(title,0),(entry,154)]:
            self.assertTrue(image['url'].endswith(f'/page/n{leaf}.jpg'))
            self.assertRegex(image['sha256'],r'^[0-9a-f]{64}$')
        for text in (self.page,c.FILE.with_suffix('.md').read_text()):
            for value in (title['url'],entry['url'],'printed page 76','by April 1981'):
                self.assertIn(value,text)
        self.assertEqual(self.result['arcs']['cape81_mount81'],self.result['arcs']['cape89_mount89'])
        altered = copy.deepcopy(self.d)
        altered['points']['cape81'][3] += 1
        with self.assertRaises(ValueError):
            c.calculate(altered)

    def test_island_geometry_and_sources(self):
        later = self.result['exploratory_islands_1956']
        source = self.d['sources']['1956']['island_followup']
        self.assertIn('Indexed',source['access'])
        self.assertEqual(source['franklin56']['about_length_nmi'],12)
        for name,pdf,folio,dist,direction,minutes in [
                ('beaufort56',66,56,10,'NNE',13),('franklin56',143,133,60,'N',61)]:
            row = later[name]
            ref = source[name]
            self.assertEqual((ref['pdf_page'],ref['printed_page'],ref['about_nmi_from_cape'],
                              ref['direction']),(pdf,folio,dist,direction))
            lower = 6371.0088*math.radians(minutes/60)/1.852
            self.assertEqual(row['min_nmi_fixed_latitudes'],round(lower,2))
            self.assertGreater(lower,dist)
            self.assertGreater(row['cape56']['nmi'],row['hypothesis']['nmi'])
            self.assertGreater(row['hypothesis']['nmi'],lower)
            self.assertTrue(self.d['locators'][name].endswith(f'#page={pdf}'))
            for label,lon in [('cape56',165),('hypothesis',166)]:
                d,az = vector((-77-8/60,lon+35/60),self.points[name])
                self.assertEqual(row[label],dict(nmi=round(d/1.852,2),bearing=round(az,2)))
                for text in (self.page,c.FILE.with_suffix('.md').read_text()):
                    for value in (self.d['locators'][name],f'{d/1.852:.2f} nmi',f'{az:.2f}°','HTTP 403'):
                        self.assertIn(value,text)

    def test_islands_cannot_change_original_results(self):
        altered = copy.deepcopy(self.d)
        altered['points']['franklin56'] = altered['points']['head56']
        result = c.calculate(altered)
        key = 'exploratory_islands_1956'
        self.assertNotEqual(result.pop(key),self.result[key])
        self.assertEqual(result,{k:v for k,v in self.result.items() if k!=key})

    def test_independent_arcs(self):
        self.points['hypothesis'] = c.point([77,8,166,35])
        for pair,r in self.result['arcs'].items():
            k,j = pair.split('_')
            d,az = vector(self.points[k],self.points[j])
            self.assertAlmostEqual(d,r['km'],places=4)
            self.assertAlmostEqual(az,r['bearing'],places=3)
            self.assertAlmostEqual(d/1.852,r['nmi'],places=3)
        self.assertGreater(self.result['arcs']['hypothesis_capeNZ']['km'],3)

    def test_nzgb_amendment(self):
        notice = self.d['sources']['NZGB']
        self.assertEqual((notice['gazetted'],notice['schedule'],notice['feature']),
                         ('2026-03-06',14,'Bernacchi Head'))
        self.assertEqual(notice['signed_decimal_lat_lon'],[-76.17949,168.39024])
        d,bearing = vector((-76-9/60,168+20/60),(-76.17949,168.39024))
        amended = self.result['separate_head56_to_nzgb2026']
        self.assertAlmostEqual(amended['km'],d,places=4)
        self.assertAlmostEqual(amended['bearing'],bearing,places=3)
        self.assertEqual((amended['direction_ok'],amended['distance_ok'],amended['target']),
                         (True,False,False))
        self.assertIn(notice['url'],self.page)
        self.assertIn(f'{d:.2f} km southeast at {bearing:.2f}°',self.page)
        self.assertIn('76.17949° S, 168.39024° E',self.page)
        self.assertIn('76°08′ S, 168°20′ E',self.page)
        self.assertEqual(self.result['arcs']['head56_headNZ']['km'],1.8533)
        self.assertEqual(self.result['arcs']['head56_headNZ']['bearing'],0)
        self.assertIn('gaz_id=112783',self.d['locators']['headNZ'])

    def test_sensitivity_cannot_replace_locked_inputs(self):
        d = copy.deepcopy(self.d)
        d['sources']['NZGB']['signed_decimal_lat_lon'] = [-76.2,168.5]
        changed = c.calculate(d)
        self.assertTrue(changed['separate_head56_to_nzgb2026']['target'])
        for key in ('original','arcs','overlay'):
            self.assertEqual(changed[key],self.result[key])
        for field,value in [('feature','Cape Bernacchi'),('schedule',12),
                            ('signed_decimal_lat_lon',[168.39024,-76.17949])]:
            with self.assertRaises(ValueError):
                c.amended_head(self.points['head56'],dict(d['sources']['NZGB'],**{field:value}))

    def test_variant_and_unit(self):
        source = self.d['sources']['1956']
        self.assertEqual(source['mount_bird_wording'],'about 7 mi. S. of Cape Bird')
        self.assertIn(source['unit_url'],self.page)
        for text in (self.page,(c.FILE.with_suffix('.md')).read_text()):
            for term in (source['mount_bird_wording'],'nautical miles','historical variant',
                         'Victoria Land','Bernacchi, Cape','Schedule 14','March 6, 2026'):
                self.assertIn(term,text)
            self.assertNotIn('Cape Bernacchi is a different',text)

    def test_minute_rounding(self):
        from itertools import product
        a,b = self.points['cape56'],self.points['mount56']
        bound = self.result['rounding_1956']
        self.assertGreater(bound['min_separation_nmi'],15.8)
        self.assertLess(bound['min_separation_nmi'],15.9)
        for offsets in product((-.5,0,.5),repeat=4):
            lat,lon,q,y = [v+d/60 for v,d in zip((*a,*b),offsets)]
            distance,_ = vector((lat,lon),(q,y))
            self.assertGreater(distance/1.852,bound['min_separation_nmi'])
            self.assertLess(abs(distance-vector(a,b)[0]),bound['max_change_km'])

    def test_prevent_substitution(self):
        bad = copy.deepcopy(self.d)
        bad['points']['headNZ'][1] += 1
        with self.assertRaises(ValueError):
            c.calculate(bad)
        with self.assertRaises(ValueError):
            c.point([77,60,166,41])

    def test_projection(self):
        self.assertEqual(c.grid(-78,163),(7000000,5000000))
        self.assertEqual(self.d['chart']['square_sw_m'],[7091000,5090000])
        self.assertEqual(len(self.result['cross_errors_m']),2)
        self.assertLess(max(self.result['cross_errors_m']),11)
        # On the two standard parallels, the grid's local scale should be unity.
        for lat in (-76-40/60,-79-20/60):
            e2 = 1-(1-1/298.257222101)**2
            phi = math.radians(lat)
            parallel = 6378137*math.cos(phi)/math.sqrt(1-e2*math.sin(phi)**2)
            delta = math.dist(c.grid(lat,166),c.grid(lat,166.001))
            self.assertAlmostEqual(delta,parallel*math.radians(.001),places=6)

    def test_square_distances(self):
        self.assertEqual(c.bounds((500,500),(0,0),0),[0,.707])
        self.assertEqual(c.bounds((-3000,5000),(0,0),0),[5,6.403])
        for key,r in self.result['overlay'].items():
            for pad,metric in [(0,'square_km'),(1000,'expanded_km')]:
                e,n = self.d['chart']['square_sw_m']
                x,y = r['grid_m']
                xedges = (e-pad,e+1000+pad)
                yedges = (n-pad,n+1000+pad)
                candidates = [math.hypot(i-x,j-y)/1000 for i in xedges for j in yedges]
                if min(xedges)<=x<=max(xedges):
                    candidates.extend(abs(j-y)/1000 for j in yedges)
                    if min(yedges)<=y<=max(yedges):
                        candidates.append(0)
                if min(yedges)<=y<=max(yedges):
                    candidates.extend(abs(i-x)/1000 for i in xedges)
                for value,expected in zip(r[metric],(min(candidates),max(candidates))):
                    self.assertAlmostEqual(value,expected,delta=.0006)
        overlay = self.result['overlay']
        self.assertEqual(overlay['cape89']['square_km'][0],0)
        self.assertGreater(overlay['hypothesis']['expanded_km'][0],2)
        self.assertGreaterEqual(overlay['cape56']['expanded_km'][0],26)

    def test_plot_relative_to_peak(self):
        self.points['hypothesis'] = c.point([77,8,166,35])
        for key,start,end in [('early','mount56','cape56'),('trial','mount56','hypothesis'),
                              ('later','mount89','cape89')]:
            x,y,dist = re.search(key+r":\[([\d.]+),([\d.]+),'([\d.]+)'",self.page).groups()
            d,bearing = vector(self.points[start],self.points[end])
            self.assertEqual(dist,f'{d/1.852:.2f}')
            self.assertAlmostEqual(float(x),245+6.4*d*math.sin(math.radians(bearing)),places=2)
            self.assertAlmostEqual(float(y),146-6.4*d*math.cos(math.radians(bearing)),places=2)
        self.assertAlmostEqual(82.97,7*1.852*6.4,places=2)
        self.assertIn('aria-live="polite"',self.page)
        self.assertIn('role="img"',self.page)

    def test_link_only_chart(self):
        self.assertIn(self.d['chart']['url'],self.page)
        self.assertNotRegex(self.page,r'<(?:img|image|iframe)|data:image')
        for name in ['index.html','contributions.html','navigation.js']:
            self.assertIn('cape-bird.html',(c.ROOT/'docs'/name).read_text())
        for source in [self.d['chart'],self.d['sources']['1956'],self.d['sources']['1989']]:
            self.assertRegex(source['sha256'],r'^[0-9a-f]{64}$')


if __name__=='__main__':
    unittest.main()

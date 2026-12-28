"""Independent threshold reachability checks and Maud Rise receipt regressions."""
from copy import deepcopy
from random import Random
import re
import unittest

import maud_rise as m


def reached(grid,w,h,level,diag,pad):
    """Set expansion at one threshold. No priority queue or path optimization."""
    allowed = {(i//w,i%w) for i,x in enumerate(grid) if x<=level}
    found = {(r,c) for r,c in allowed if min(r,c,h-r-1,w-c-1)==pad and grid[r*w+c]==150}
    while True:
        more = {(r,c) for r,c in allowed-found if any(
            max(abs(r-i),abs(c-j))<=1 if diag else abs(r-i)+abs(c-j)==1 for i,j in found)}
        if not more:
            return {r*w+c for r,c in found}
        found |= more


class Geometry(unittest.TestCase):
    def test_flood_at_every_threshold(self):
        rng = Random(189)
        for trial in range(18):
            w,h = 7,9
            grid = [rng.choice([150,340,450,720,950,m.BLOCK]) for _ in range(w*h)]
            for r in range(3):
                grid[r*w:r*w+3] = [150]*3
            wide = m.expand(grid,w,h)
            for step,cost,pad in [(False,grid,0),(True,grid,0),(False,wide,1)]:
                actual = m.flood(cost,w,h,step,pad)
                for limit in sorted(set(cost)-{m.BLOCK}):
                    self.assertEqual({i for i,v in enumerate(actual) if v<=limit},
                                     reached(cost,w,h,limit,step,pad))

    def test_diagonal_and_blocked(self):
        x = [150,800,900,900,150,900,900,900,900]
        self.assertEqual(m.flood(x,3,3)[4],800)
        self.assertEqual(m.flood(x,3,3,True)[4],150)
        self.assertEqual(m.component(x,4,799,3,3),{4})
        self.assertEqual(m.component(x,4,800,3,3),{0,1,4})
        self.assertEqual(m.component(x,4,149,3,3),set())
        x[1:] = [m.BLOCK]*8
        self.assertEqual(m.flood(x,3,3)[4],m.BLOCK)
        with self.assertRaises(ValueError):
            m.flood([500]*9,3,3)

    def test_patch_and_tie(self):
        x = [150]*25
        x[12] = 850
        square = m.expand(x,5,5)
        self.assertEqual(square[4],m.BLOCK)
        self.assertEqual(square[6],850)
        self.assertEqual(m.pick(x,[(4,1),(1,9),(1,7)]),(7,150,1))
        with self.assertRaises(ValueError):
            m.pick(square,[(0,4)])

    def test_projection(self):
        self.assertEqual([len(m.candidates(lon)) for lon in m.SITES.values()],[202,202,204])
        x,y = m.center(2.5)
        self.assertAlmostEqual(x,119.96665,4)
        self.assertAlmostEqual(y,2747.68807,4)
        self.assertEqual(m.center(-2.5),(-x,y))
        self.assertEqual(divmod(min(m.candidates(2.5))[1],316),(64,162))

    def test_threshold_edges(self):
        self.assertTrue(m.strong(dict(patch=500,escape=800)))
        self.assertFalse(m.strong(dict(patch=501,escape=801)))
        self.assertFalse(m.strong(dict(patch=500,escape=799)))
        self.assertEqual(m.margin(dict(patch=700,escape=600)),0)
        with self.assertRaises(ValueError):
            m.decode(b'<html>unavailable</html>')


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps,cls.series = m.load()
        cls.views = m.chart_data()

    def test_sources(self):
        self.assertEqual(len(self.maps),16)
        self.assertEqual(len({a['sha256'] for a in self.maps.values()}),16)
        self.assertEqual(sum(a['bytes'] for a in self.maps.values()),9669344)
        for date,a in self.maps.items():
            self.assertEqual(a['url'],m.url(date))
            self.assertEqual(set(a['sites']),set(m.SITES))
            self.assertGreater(a['floor'],0)
            for site in a['sites'].values():
                self.assertLessEqual(site['diagonal']['escape'],site['sides']['escape'])
                self.assertLessEqual(site['sides']['escape'],site['wide']['escape'])
                self.assertLessEqual(site['single']['patch'],site['sides']['patch'])
                self.assertEqual(site['exterior50'],site['sides']['escape']<=500)

    def test_gates_and_controls(self):
        for mode in m.MODES:
            result = m.evaluate(self.maps,mode)
            self.assertTrue(result['passed'])
            self.assertEqual(result['strict_wins'],list(m.DATES))
            self.assertEqual(result['counts']['summit2017'],4)
            self.assertEqual(sum(result['counts'].values()),4)
        controls = [self.maps[y+d]['sites'][s]['sides'] for y in m.YEARS for d in m.DATES
                    for s in m.SITES if (y,s)!=('2017','summit')]
        self.assertEqual(len(controls),32)
        self.assertEqual(min(x['patch'] for x in controls),684)
        self.assertEqual(max(map(m.margin,controls)),164)

    def test_no_tie_credit_or_extra_dates(self):
        changed = deepcopy(self.maps)
        for d in m.DATES[:2]:
            row = changed['2017'+d]['sites']
            row['east'] = row['summit']
        self.assertEqual(m.evaluate(changed,'sides')['gates'],[True,True,False])
        base = {y+d:self.maps[y+d] for y in m.YEARS for d in m.DATES}
        self.assertEqual(m.evaluate(self.maps,'sides'),m.evaluate(base,'sides'))

    def test_original(self):
        a = [self.maps['2017'+d]['sites']['summit'] for d in m.DATES]
        self.assertEqual([r['cells50'] for r in a],[101,116,106,92])
        self.assertEqual([r['sides']['escape'] for r in a],[792,760,792,848])
        self.assertEqual([r['wide']['escape'] for r in a],[812,784,796,860])
        self.assertTrue(all(r['sides']['patch']==150 for r in a))
        result = m.summary(self.maps,self.series)
        self.assertEqual((result['largest'],result['most_enclosed']),(['1001'],['1101']))

    def test_followup_failure(self):
        result = m.contrast(self.maps,self.series)
        self.assertEqual([p['changes'] for p in result['pairs']],
                         [[17,8,9,-4,-34],[-24,-19,-24,-42,-106],[24,30,34,33,48]])
        self.assertEqual([p['escape_change'] for p in result['pairs']],[84,88,-4])
        self.assertEqual([p['passes'] for p in result['pairs']],[False,True,False])
        self.assertTrue(all(p['eligible'] for p in result['pairs']))
        self.assertFalse(result['passed'])

    def test_followup_requires_both_predictions(self):
        series,maps = deepcopy(self.series),deepcopy(self.maps)
        for early,late in m.PAIRS:
            series[late][2]['n'] = 1
            maps[late]['sites']['summit']['sides']['escape'] = 980
        self.assertTrue(m.contrast(maps,series)['passed'])
        series['20171029'][2]['outside'] = True
        self.assertFalse(m.contrast(maps,series)['passed'])

    def test_chart_data_and_connected_components(self):
        self.assertEqual(set(self.views),set(self.series))
        for stamp,v in self.views.items():
            a = self.maps[stamp]['sites']['summit']
            r,c = a['sides']['rc']
            self.assertEqual(v['seed'],[c-138,r-20])
            seed = (r-20)*50+c-138
            e = a['sides']['escape']
            self.assertEqual([f['limit'] for f in v['frames']],[*m.LEVELS,e-1,e])
            previous = set()
            for i,frame in enumerate(v['frames']):
                cells = ''.join(k*int(n) for n,k in re.findall(r'(\d+)([LOISX])',frame['runs']))
                self.assertEqual(len(cells),3200)
                self.assertEqual(cells[seed],'S' if i<6 else 'O')
                self.assertEqual(cells[44*50+24],cells[seed])
                if i<5:
                    eligible = [int(k in 'LX') for k in cells]
                    g = m.component(eligible,seed,0,50,64)
                    self.assertEqual(g,{i for i,x in enumerate(cells) if x=='S'})
                    self.assertTrue(previous<=g)
                    self.assertEqual(len(g),frame['n'])
                    self.assertEqual(self.series[stamp][i],dict(n=len(g),outside=False))
                    previous = g
            self.assertEqual(self.series[stamp][2]['n'],a['cells50'])

    def test_shared_core(self):
        overlap = m.overlap(self.views)
        self.assertEqual([v['shared'] for v in overlap['counts']],[14,28,45,68,114])
        self.assertTrue(all(v['includes_nearest'] for v in overlap['counts']))


if __name__=='__main__':
    unittest.main()

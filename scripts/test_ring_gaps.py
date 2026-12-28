"""Offline source, scoring and weather regressions."""
import json
from unittest import TestCase, main
from unittest.mock import patch
import ring_gaps as g


class GapTests(TestCase):
    def setUp(self):
        self.d=json.loads(g.RECEIPT.read_text())

    def test_hashes(self):
        for path,pin in [(g.PLAN,g.PLAN_PIN),(g.GAUGE_PLAN,g.GAUGE_PIN),(g.RANKS,g.RANK_PIN),
                         (g.RECEIPT,'e0b8a763b697dfcbbddca790757d65e9d351b63e95a471ee77ceda655390f78a')]:
            self.assertEqual(g.sha256(path.read_bytes()).hexdigest(),pin)
        with patch.object(g.subprocess,'check_output',return_value=b'partial'):
            with self.assertRaises(ValueError):
                g.read('nm571.rwl')
            with self.assertRaises(ValueError):
                g.rain()

    def test_precision_and_codes(self):
        rows=['SERIES  1800     1     0    -8  -999   999',
              'SECOND  1800    10 -9999']
        data=g.tucson(rows,0)
        self.assertEqual(data['SERIES',1800],data['SECOND',1800])
        self.assertEqual([data['SERIES',y] for y in range(1800,1804)],[10,0,-8,-999])
        self.assertNotIn(('SECOND',1801),data)
        for bad in [rows*2,[rows[0][:-6]],['SERIES  1800   999    12   999']]:
            with self.assertRaises(ValueError):
                g.tucson(bad,0)

    def test_table(self):
        lines=['age_CE\tA_raw\tB_raw']+[f'{y}\tNA\t0.03' for y in range(1800,1960)]
        self.assertEqual(g.tabular(lines),{('B',y):30 for y in range(1800,1960)})
        for bad in [lines[:-1],lines+[lines[-1]],[lines[0].replace('B_', 'A_')]+lines[1:]]:
            with self.assertRaises(ValueError):
                g.tabular(bad)

    def test_rank_and_selection(self):
        self.assertEqual(g.rank([4,3,3,0]),[4,2.5,2.5,1])
        a=dict(n=5,ranks=[1,2]+[4]*8)
        b=dict(n=10,ranks=[2,1]+[4]*8)
        self.assertEqual(g.choose(a,b),dict(combined=0,wide=2,sandia=0,catalina=1))
        a['n']=4
        self.assertFalse(g.choose(a,b))

    def test_incomplete_series(self):
        a={(s,t): s if t!=1800 else v for s,v in enumerate([-8,0,2,-999,5],1) for t in range(1800,1810)}
        del a[5,1807]
        self.assertEqual(len(g.complete(a,1800)),2)
        self.assertEqual(len(g.complete(a,1800,True)),1)

    def test_zero_free_tied_and_single(self):
        def trial(z,n=20):
            return dict(n=n,zeros=z+[0]*(10-len(z)),tucson={'picks':{'combined':0}})
        result=g.evaluate([trial([0]),trial([1]),trial([2,2]),trial([3]),trial([2],19)])
        self.assertEqual((result['n'],result['hits'][0]),(4,1))
        self.assertFalse(result['meets_rules'])
        self.assertFalse(g.evaluate([trial([3]),trial([0,3])]*5)['meets_rules'])

    def test_recount(self):
        rows=self.d['decades']
        self.assertEqual(g.summary(rows),self.d['results'])
        self.assertEqual([r['start'] for r in rows],list(g.DECADES))
        pred=json.loads(g.RANKS.read_text())
        for d,p in zip(rows,pred['decades']):
            for key in ['tucson','positive','tabular']:
                self.assertEqual(d[key],p[key])
                self.assertEqual(g.choose(*d[key]['sites']),d[key]['picks'])
        results=self.d['results']
        for k,h,c in [('holdout',5,39),('early',0,7),('wide',0,0),('positive',5,39),
                      ('catalina',2,23),('sandia',5,77)]:
            self.assertEqual((results[k]['hits'][0],results[k]['captured']),(h,c))
        self.assertEqual(results['holdout']['hits'],[5,0,0,0,0,1,1,0,0,0])
        self.assertEqual(results['holdout']['entries'],135)
        self.assertEqual(rows[-1]['zeros'],[0,40,0,0,0,0,0,0,0,30])
        self.assertEqual((rows[-1]['n'],rows[-1]['tucson']['picks']['combined']),(70,6))

    def test_tie_changes_gate(self):
        rows=self.d['decades'][6:]
        self.assertTrue(g.evaluate(rows)['meets_rules'])
        x,y=rows[8]['tucson']['sites']
        scores=[a+b for a,b in zip(x['ranks'],y['ranks'])]
        self.assertEqual([i for i,v in enumerate(scores) if v==min(scores)],[6,8])
        rows[8]['tucson']['picks']['combined']=8
        self.assertFalse(g.evaluate(rows)['meets_rules'])
        with self.assertRaises(ValueError):
            g.summary(rows)

    def test_precipitation(self):
        def check(day):
            return g.season({(1949,12):' '*21+day+'    1   '*30},1950,[12])
        self.assertEqual(check('    0T  ')['mm'],3)
        for v in ['    0P  ','    0 X ','-9999   ']:
            self.assertIsNone(check(v)['mm'])
        self.assertEqual(g.season({},1952,[2])['missing'],29)

    def test_gauge_record(self):
        s=self.d['seasons']
        self.assertEqual(g.wetness(s),self.d['wetness'])
        self.assertEqual(s[11]['cool']['missing'],6)
        self.assertIsNone(s[11]['cool']['mm'])
        self.assertEqual([s[i]['cool']['mm'] for i in [16,19]],[119.1,66.9])
        self.assertEqual(self.d['wetness']['summer'][16],1)
        self.assertEqual(sum(t['summer']['mm'] is not None for t in s[10:]),10)


if __name__=='__main__':
    main()

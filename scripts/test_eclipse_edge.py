"""Offline regressions for the dim-rim comparison."""
import json
import math
from unittest import TestCase, main
from unittest.mock import patch

import eclipse_edge as e


class EclipseTest(TestCase):
    def setUp(self):
        self.data=json.loads(e.REPORT.read_text())

    def test_pins_and_range(self):
        self.assertEqual(e.sha256(e.PLAN.read_bytes()).hexdigest(),e.PLAN_PIN)
        self.assertEqual(e.sha256(e.REPORT.read_bytes()).hexdigest(),
                         '53215281a950c2f0a1667d3f364c83341ae389987ff88ee7191c4c38b7913923')
        self.assertEqual((e.FIRST,e.LAST),(11080800,11197439))
        with patch.object(e.subprocess,'check_output',return_value=b'html'):
            with self.assertRaises(ValueError):
                e.fetch('example',500,'invalid')
        with self.assertRaises(ValueError):
            e.parse(b'short','12345')

    def test_clock_flags_and_identity(self):
        lines=[]
        for i in range(1,865):
            dt=e.datetime(2023,10,13)+e.timedelta(minutes=5*i)
            value=-99999 if i==1 else 0
            fields=['12345',dt.strftime('%Y%m%d'),dt.strftime('%H%M'),'a','b','c','-108','38',
                    '0','0',str(value),str(int(i==2))]+['0']*11
            lines.append((' '.join(fields).ljust(134)+'\n').encode())
        data=b''.join(lines)
        loc,obs=e.parse(data,'12345')
        self.assertEqual(loc,(38,-108))
        self.assertIsNone(obs['13'][5])
        self.assertIsNone(obs['13'][10])
        self.assertEqual(obs['13'][15],0)
        for item in [data.replace(b'0005',b'0010',1),data.replace(b'12345',b'12346',1),
                     data.replace(b'-108',b'-109',1)]:
            with self.assertRaises(ValueError):
                e.parse(item,'12345')

    def test_nasa_centerline(self):
        # Published 2023 Oct 14 path table. Latitudes and west longitudes in degrees and minutes.
        for t,lat,lon,k in [(984,40+43.5/60,-116-28.5/60,.944),
                            (990,37+59.8/60,-111-10.2/60,.945),
                            (994,36+20.5/60,-108-23.2/60,.946)]:
            x,y,r=e.geometry(t,lat,lon)
            self.assertLess(math.hypot(x,y),.0001)
            self.assertAlmostEqual(r,k,delta=.0005)
        with self.assertRaises(ValueError):
            e.geometry(800,36,-110)

    def test_analytic_overlap(self):
        self.assertEqual(e.light(2,.95),(1,1))
        self.assertEqual(e.light(0,1),(0,0))
        self.assertEqual(e.light(0,0),(1,1))
        for d in [.11,.3,.6,.95,1.5,1.9]:
            k=.945
            x=(d*d+1-k*k)/(2*d)
            overlap=math.acos(x)+k*k*math.acos((d-x)/k)-d*math.sqrt(1-x*x)
            self.assertAlmostEqual(e.light(d,k)[0],1-overlap/math.pi,delta=.0001)
        uniform,dark=e.light(0,.9)
        self.assertAlmostEqual(uniform,.19,places=6)
        self.assertAlmostEqual(dark,(.4*.19+.4*.19**1.5)/.8,delta=.0001)
        self.assertGreater(e.light(1.5,.95)[1],e.light(1.5,.95)[0])

    def test_all_model_curves(self):
        for s in self.data['stations'].values():
            calc=e.curves(s['loc'])
            for saved,row in zip(s['rows'],calc):
                self.assertEqual(len(saved),6)
                for x,y in zip(saved,row):
                    self.assertAlmostEqual(x,y,places=8)
            self.assertEqual(calc[0][1],1)
            self.assertEqual(calc[-1][1],1)
        self.assertEqual((e.samples(990)[0],e.samples(990)[-1]),(985.25,989.75))

    def test_missing_baseline(self):
        obs={m:100 for m in range(890,1166,5)}
        obs[895]=None
        self.assertNotIn('primary',e.daily(obs,(37,-111),e.curves((37,-111))))

    def test_eligibility_and_sign(self):
        rows=[[j,.8 if j<3 else .25,.82 if j<3 else .20] for j in range(10)]
        ok=[r[2] for r in rows]
        ok[0]=None
        s=e.score(rows,ok)
        self.assertTrue(s['eligible'])
        self.assertLess(s['deep_delta'],0)
        self.assertGreater(s['shallow_delta'],0)
        self.assertEqual(s['rim'],0)
        ok[1]=None
        self.assertFalse(e.score(rows,ok)['eligible'])

    def test_gate_requires_both_signs_and_four_sites(self):
        row=dict(uniform=.05,rim=.03,shallow_delta=.01,deep_delta=-.04)
        self.assertEqual(e.summarize([row]*3)['verdict'],'inconclusive')
        self.assertEqual(e.summarize([row]*4)['verdict'],'pass')
        for bad in [dict(shallow_delta=0),dict(deep_delta=.02),dict(rim=.043)]:
            self.assertEqual(e.summarize([{**row,**bad}]*4)['verdict'],'fail')

    def test_replay(self):
        e.check(self.data)
        res=self.data['results']
        self.assertEqual([res[k]['verdict'] for k in ('primary','first','last')],['pass','fail','fail'])
        self.assertEqual(res['placebo'],dict(n=8,no_eclipse_wins=8))
        self.assertEqual((res['primary']['wins'],res['primary']['signs']),(4,3))
        self.assertAlmostEqual(res['primary']['reduction'],.243414,places=6)
        self.assertEqual(sum(s['days']['14']['available'] for s in self.data['stations'].values()),111)
        self.assertEqual(len(res['omissions']),4)
        self.assertTrue(all(o['verdict']=='inconclusive' for o in res['omissions'].values()))
        for d in self.data['stations']['CO_Cortez_8_SE']['days'].values():
            self.assertNotIn('primary',d)
            self.assertEqual(d['available'],0)

    def test_detector_rejects_changes(self):
        self.data['stations']['UT_Torrey_7_E']['days']['14']['ratios'][17]=.9
        with self.assertRaises(ValueError):
            e.check(self.data)


if __name__=='__main__':
    main()

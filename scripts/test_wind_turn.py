"""Regression checks for the paired cyclone reach experiment."""
from datetime import datetime, timedelta
import json
import unittest
from unittest.mock import patch

import wind_turn as w

T = datetime(2020, 1, 1)


def fix(hour, east, wind=50, lat=20, r=(10,10,10,10)):
    return dict(time=T+timedelta(hours=hour), east=east, north=0, wind=wind, latitude=lat, radii=r)


class WindTurn(unittest.TestCase):
    def test_pins(self):
        self.assertEqual(w.sha256(w.PLAN.read_bytes()).hexdigest(), w.PIN)
        self.assertEqual(w.sha256(w.CLOCK.read_bytes()).hexdigest(), w.CLOCK_PIN)
        self.assertEqual(w.sha256(w.REPORT.read_bytes()).hexdigest(),
                         'ce9b6748954460a316d3bca62847b2346d9f767f836e36922d6a4b7573e31440')
        with patch.object(w.subprocess,'check_output',return_value=b'Bad response'):
            with self.assertRaises(ValueError):
                w.download('Atlantic')

    def test_header_and_rows(self):
        line = '20040101, 0000, , TS, 13.0N, 55.2W, 50, 990, 20, 30, 40, 50,' + '0,'*8+'0\n'
        src = 'AL012004, ANY, 1,\n'+line
        key, track = next(w.storms(src.encode(),'Atlantic'))
        self.assertEqual(key,'AL012004')
        self.assertEqual(next(iter(track.values())),(130,-552,'TS',50,[20,30,40,50]))
        for bad in [src+src, src.replace('1,\n','2,\n'), src.replace('1,\n','2,\n')+line,
                    src.replace('13.0N','93.0N'),src.replace('AL','CP')]:
            with self.assertRaises(ValueError):
                list(w.storms(bad.encode(),'Atlantic'))

    def test_dateline(self):
        self.assertEqual(w.displacement((0,1790),(0,-1790)), (120,0))
        self.assertEqual(w.displacement((0,-1790),(0,1790)), (-120,0))

    def test_neighbors_and_zero(self):
        p = (0,0,'TS',40,[5,5,0,0])
        track = {T:p, T-w.STEP:(0,-5,'TD',20,[]), T+w.STEP:(0,5,'EX',35,[])}
        self.assertEqual(len(w.fixes(track, w.Counter())),1)
        for row in [(0,0,'TS',40,[0]*4),(0,0,'TS',40,[-999,0,0,5]),
                    (0,0,'SS',45,[10]*4),(0,0,'TS',39,[10]*4)]:
            self.assertEqual(w.fixes({**track,T:row},w.Counter()),[])
        for new in [(0,4,'TD',15,[]),(20,5,'EX',35,[])]:
            self.assertFalse(w.fixes({**track,T+w.STEP:new}, w.Counter()))
        del track[T+w.STEP]
        self.assertFalse(w.fixes(track,w.Counter()))

    def test_selection(self):
        a,b,c,d = fix(0,80),fix(24,-80,55),fix(48,-80),fix(72,-90)
        primary, same = w.select([d,c,b,a])
        self.assertEqual(primary, [c,a])
        self.assertEqual(same,(b,d))
        c['radii'] = (0,200,10,0)
        self.assertEqual(w.select([a,b,c,d])[0],primary)
        self.assertIsNone(w.select([a,fix(18,-80),fix(24,-80,66)])[0])
        self.assertIsNotNone(w.select([a,fix(24,-80,65)])[0])

    def test_relative_rank_and_ties(self):
        a = fix(0,-90,r=(30,0,0,20))
        b = fix(24,90,r=(20,10,10,20))
        c = fix(48,90,r=(15,0,0,10))
        rows = [dict(pair=[a,x],control=None) for x in [b,c]]
        d = w.tally(rows)
        self.assertEqual((d['ranked'],d['ties'],d['switched'],d['verdict']), (1,1,0,'inconclusive'))
        self.assertEqual(w.score(b,True),0)

    def test_gate(self):
        a,b = fix(0,-90,r=(30,0,0,30)),fix(24,90,r=(0,30,30,0))
        pair = dict(pair=[a,b],control=None)
        self.assertEqual(w.tally([pair]*19)['verdict'],'inconclusive')
        self.assertEqual(w.tally([pair]*20)['verdict'],'pass')
        # A single long northeast spoke also wins the rotated comparison.
        a['radii'], b['radii'] = (30,0,0,0),(0,0,30,0)
        self.assertEqual(w.tally([pair]*20)['verdict'],'fail')

    def test_clock_greedy_no_reuse(self):
        targets = [dict(id=k,pair=[fix(0,-90,lat=y),fix(24,90,lat=y)]) for k,y in [('A',20),('B',30)]]
        pool = {24:[(k,[fix(0,-70,lat=y),fix(24,-70,lat=y)]) for k,y in [('X',20),('Y',19)]]}
        w.match_clock(targets,pool)
        self.assertEqual([t['available'] for t in targets],[2,1])
        self.assertEqual([t['clock']['id'] for t in targets],['Y','X'])

    def test_evidence(self):
        data = json.loads(w.REPORT.read_text())
        for key,n,hits,flips,early,verdict,clock,tight in [
                ('Atlantic',52,46,27,45,'pass',(16,19),(2,5)),
                ('Pacific',14,11,5,13,'inconclusive',(12,13),(8,8))]:
            part = data['basins'][key]
            rows = part['records']
            result = w.summaries(rows)
            self.assertEqual(result,part['results'])
            self.assertEqual(tuple(result['all'][k] for k in ('n','ranked','switched','west_first','verdict')),
                             (n,hits,flips,early,verdict))
            self.assertEqual(len({r['id'] for r in rows}),n)
            controls = [r['clock']['id'] for r in rows if 'clock' in r]
            self.assertEqual(len(set(controls)),len(controls))
            self.assertFalse(set(controls)&{r['id'] for r in rows})
            for label, expected in [('clock',clock),('tighter',tight)]:
                self.assertEqual((result[label]['wins'],result[label]['n']),expected)
            for r in rows:
                a,b = r['pair']
                self.assertLess(a['east'],0)
                self.assertGreater(b['east'],0)
                for p in [a,b]:
                    self.assertGreaterEqual(abs(p['east']),max(60,abs(p['north'])))
                    self.assertGreater(sum(p['radii']),0)
                    self.assertGreaterEqual(min(p['radii']),0)
                def elapsed(pair):
                    x,y = [datetime.fromisoformat(p['time'][:-1]) for p in pair]
                    return abs(x-y)
                self.assertGreaterEqual(elapsed([a,b]),timedelta(hours=24))
                self.assertLessEqual(abs(a['wind']-b['wind']),15)
                if r['control']:
                    x,y = r['control']
                    self.assertGreater(x['east']*y['east'],0)
                if 'clock' in r:
                    pair = r['clock']['pair']
                    self.assertEqual(elapsed(pair),elapsed([a,b]))
                    self.assertLessEqual(max(w.lat_gaps(pair,[a,b])),100)
                    for target,p in zip([a,b],pair):
                        self.assertLess(p['east'],0)
                        self.assertLessEqual(abs(target['wind']-p['wind']),10)


if __name__=='__main__':
    unittest.main()

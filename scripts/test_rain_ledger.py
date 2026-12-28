"""Offline checks. Set RAIN_CSV to exercise the complete selected input."""
import csv
from decimal import Decimal
import hashlib
import json
import math
import os
from pathlib import Path
import unittest

import rain_ledger as r


def centred(x):
    # Pairwise wins minus losses, equivalent to twice the centred midrank.
    return [sum((v > t) - (v < t) for t in x) for v in x]


def rho(a, b):
    u, v = centred(a), centred(b)
    return sum(x*y for x,y in zip(u,v)) / math.sqrt(sum(x*x for x in u)*sum(y*y for y in v))


class Rules(unittest.TestCase):
    def test_coverage_and_flags(self):
        rows = ['station,year,month,rain_mm'] + [f'{s},{y},{m},0.1' for s,y,m in sorted(r.KEYS)]
        def parse(lines):
            return r.read_csv(('\n'.join(lines)+'\n').encode())
        data = parse(rows)
        self.assertEqual(len(data), 408)
        self.assertEqual(sum(k[0]=='Oxford' for k in data), 168)
        self.assertEqual(set(r.POOL), set(range(1932,1952)))
        self.assertTrue(set(r.CONTROLS).isdisjoint(r.POOL))
        for lines in (rows[:-1], rows+[rows[-1]], rows[:1]+rows[2:],
                      rows[:-1]+[rows[-1]+'*'], rows[:-1]+['Ross,1951,12,---'],
                      rows[:-1]+['Ross,1952,1,0.1']):
            with self.assertRaises(ValueError):
                parse(lines)
        with self.assertRaises(ValueError):
            r.replay('\n'.join(rows).encode())

    def test_midranks_and_constant(self):
        a, b = [2,2,1,6,9,6], [2,3,1,6,6,6]
        self.assertEqual(r.ranks(a), [2.5,2.5,1,4.5,6,4.5])
        self.assertAlmostEqual(r.correlation(r.ranks(a), r.ranks(b)), rho(a,b))
        self.assertIsNone(r.score([4]*6, {1:a, 2:b})[1])
        self.assertIsNone(r.score(a, {1:[4]*6, 2:b})[1])

    def test_inclusive_cutoffs(self):
        self.assertTrue(r.choose(.75, .65))
        self.assertFalse(r.choose(.749999, .1))
        self.assertFalse(r.choose(.75, .650001))
        self.assertFalse(r.choose(1, 1))

    def test_ties_are_not_unique_winners(self):
        data = [1,3,2,4,6,5]
        result = r.trial(1, data, {1:data, 2:data})
        self.assertEqual((result['first'], result['true_rank']), (2,1))
        self.assertIsNone(result['accepted'])
        self.assertIsNone(result['total_nearest'])

    def test_truth_is_used_only_for_grading(self):
        data = [1,2,3,4,5,6]
        pool = {1:data, 2:data[::-1]}
        for y in (1,2,3):
            self.assertEqual(r.trial(y, data, pool)['accepted'], 1)

    def test_gate_keeps_all_denominators(self):
        rows = r.verify()['runs']['12']['decisions']
        with self.assertRaises(ValueError):
            r.summary(rows[:-1])
        for i, change in [(0,dict(accepted=None)), (3,dict(accepted=1948)), (-1,dict(accepted=1948))]:
            altered = list(rows)
            altered[i] = {**rows[i], **change}
            self.assertFalse(r.summary(altered)['meets_rule'])
        self.assertFalse(r.summary([{**v,'total_nearest':v['query']} for v in rows])['meets_rule'])


class Evidence(unittest.TestCase):
    def setUp(self):
        self.d = r.verify()

    def test_local_plan(self):
        note = r.RECEIPT.with_suffix('.md').read_text()
        lines = note.split('```text\n')[1].split('```')[0].splitlines()
        raw = '\n'.join(lines[:-2] + [line+' ' for line in lines[-2:]]) + '\n'
        self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(), self.d['protocol_sha256'])
        self.assertIn(r.CREDIT, note)

    def test_all_choices_and_comparators(self):
        for n, accepted, totals, stats in [
            ('12', {y:y for y in (1939,1940,1941,1944,1945)},
             [1937,1945,1943,1945,1944,1944,1938,1945,1939,1951,1938,1938,1939,1939],
             (7,5,0,2,0,7,1,7,True)),
            ('6', {1940:1937,1944:1944,1945:1945,1931:1935},
             [1933,1935,1950,1942,1942,1944,1942,1942,1932,1948,1942,1938,1945,None],
             (3,2,1,4,1,6,2,6,False))]:
            run = self.d['runs'][n]
            self.assertEqual([v['total_nearest'] for v in run['decisions']], totals)
            self.assertEqual({v['query']:v['accepted'] for v in run['decisions'] if v['accepted']}, accepted)
            keys = 'unique_first correct wrong abstained false_controls controls_rejected total_correct total_controls_assigned meets_rule'
            self.assertEqual(tuple(run['summary'][key] for key in keys.split()), stats)

    def test_example_both_lengths(self):
        full, short = [self.d['runs'][k] for k in ('12','6')]
        for actual, subset in zip(full['example_ranks'], short['example_ranks']):
            self.assertEqual(r.ranks(actual[:6]), subset)
        self.assertEqual([v[10] for v in full['example_ranks']], [12,3,12])
        self.assertEqual(short['decisions'][1]['true_rank'], 6)
        self.assertEqual(short['decisions'][3]['margin'], 0)
        self.assertLess(full['decisions'][3]['margin'], .10)
        self.assertLess(full['decisions'][4]['rho'], .75)

    def test_contribution_download_and_summary(self):
        records = json.loads((r.ROOT/'docs/data/contributions.json').read_text())['records']
        record, = [v for v in records if v['page'] == r.PAGE.name]
        page = r.PAGE.read_text()
        self.assertIn(record['title'], page)
        self.assertIn(r.CREDIT, record['credit'])
        for run, other in [('12','6')]:
            left, right = [self.d['runs'][n]['summary'] for n in (run, other)]
            for key in ('unique_first','correct','wrong','abstained','false_controls','total_correct'):
                self.assertIn(f"<td>{left[key]}/7</td><td>{right[key]}/7</td>", page)

    def test_public_scope_and_links(self):
        page = r.PAGE.read_text()
        self.assertEqual(r.render(page, self.d), page)
        self.assertEqual(page.count('class="sheet"'), 2)
        for phrase in ['simulated the missing dates', '1935 to a strip from 1931',
                       '0.75', '0.10', '408', 'oxforddata.txt', 'rossonwyedata.txt', r.CREDIT]:
            self.assertIn(phrase, page)
        for name in ('index.html','navigation.js','contributions.html'):
            linked = (r.ROOT/'docs'/name).read_text()
            self.assertIn('rain-ledger.html', linked)
            if name == 'contributions.html':
                self.assertIn(r.CREDIT, linked)
        for text in [page, r.RECEIPT.read_text()]:
            self.assertNotRegex(text, r'(?i)station,year,month|rain_mm|/tmp/|/Users/|mailto:|tel:|@')

    @unittest.skipUnless(os.environ.get('RAIN_CSV'), 'requires separate local extract')
    def test_all_candidate_scores_and_totals(self):
        path = Path(os.environ['RAIN_CSV'])
        self.assertEqual(r.replay(path.read_bytes()), self.d)
        with path.open() as fp:
            rows = list(csv.DictReader(fp))
        def values(s, year, n):
            months = {int(v['month']): Decimal(v['rain_mm']) for v in rows
                      if v['station']==s and int(v['year'])==year}
            return [months[i] for i in range(1,n+1)]
        count = 0
        for n in (12,6):
            archive = {y:values('Ross', y, n) for y in range(1932,1952)}
            for item in self.d['runs'][str(n)]['decisions']:
                x = values('Oxford', item['query'], n)
                scores, _, total = r.score(x, archive)
                for y, other in archive.items():
                    self.assertAlmostEqual(rho(x,other), scores[y], places=13)
                    count += 1
                gaps = sorted((abs(sum(other)-sum(x)),y) for y,other in archive.items())
                self.assertEqual(total, gaps[0][1] if gaps[0][0]<gaps[1][0] else None)
        self.assertEqual(count, 560)


if __name__ == '__main__':
    unittest.main()

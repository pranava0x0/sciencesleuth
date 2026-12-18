import unittest,json,subprocess,sys,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Pilots(unittest.TestCase):
 def setUp(self):self.data=json.loads((ROOT/'docs/cases.json').read_text())
 def test_contract(self):
  cs=self.data['cases'];self.assertEqual(len(cs),5);self.assertEqual(len({c['id'] for c in cs}),5)
  self.assertEqual([c['total'] for c in cs],sorted([c['total'] for c in cs],reverse=True))
  for c in cs:
   self.assertTrue(c['rows']);self.assertTrue(c['limits']);self.assertEqual(c['total'],sum(c['score']))
   for s in c['sources']:self.assertTrue(s[1].startswith('https://'))
 def test_kepler_boundaries(self):
  c=next(c for c in self.data['cases'] if c['id']=='kepler')
  for r in c['rows']:self.assertGreater(r['Period (days)'],100);self.assertLess(r['Radius (Earth)'],2.5);self.assertGreaterEqual(r['Score'],.9)
 def test_quotes_are_in_sources(self):
  for id,name in [('dracula','dracula.txt'),('holmes','holmes.txt')]:
   t=re.sub(r'\s+',' ',(ROOT/'data/raw'/name).read_text())
   for e in next(c for c in self.data['cases'] if c['id']==id)['evidence']:self.assertIn(e['text'],t)
 def test_idempotent(self):
  p=ROOT/'docs/cases.json';before=p.read_bytes();subprocess.run([sys.executable,'scripts/analyze.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,p.read_bytes())
if __name__=='__main__':unittest.main()

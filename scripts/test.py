import unittest,json,subprocess,sys,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw'
# data/raw is a local cache that is not committed. Tests that read it are
# skipped, not failed, when it is absent; run scripts/fetch.py to fill it.
INPUTS=['dracula.txt','holmes.txt','kepler.json','retractions.csv','met-search.json']
def cache_matches_manifest():
 """True only when every first-pass input is the snapshot docs/manifest.json records."""
 want={m['file']:m['sha256'] for m in json.loads((ROOT/'docs/manifest.json').read_text())}
 names=['data/raw/'+n for n in INPUTS]+[k for k in want if k.startswith('data/raw/met/')]
 return all((ROOT/n).exists() and hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==want.get(n) for n in names)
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
 @unittest.skipUnless((RAW/'dracula.txt').exists() and (RAW/'holmes.txt').exists(),'data/raw cache absent; run scripts/fetch.py')
 def test_quotes_are_in_sources(self):
  for id,name in [('dracula','dracula.txt'),('holmes','holmes.txt')]:
   t=re.sub(r'\s+',' ',(ROOT/'data/raw'/name).read_text())
   for e in next(c for c in self.data['cases'] if c['id']==id)['evidence']:self.assertIn(e['text'],t)
 # The Retraction Watch file and NASA table change upstream, so a fresh download
 # legitimately changes the counts. Rerun only against the recorded snapshot;
 # analyze.py rewrites docs/cases.json and docs/manifest.json.
 @unittest.skipUnless(cache_matches_manifest(),'data/raw cache absent or newer than the snapshot in docs/manifest.json')
 def test_idempotent(self):
  p=ROOT/'docs/cases.json';before=p.read_bytes();subprocess.run([sys.executable,'scripts/analyze.py'],cwd=ROOT,stdout=subprocess.DEVNULL,check=True);self.assertEqual(before,p.read_bytes())
if __name__=='__main__':unittest.main()

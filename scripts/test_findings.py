import unittest,json,re,subprocess,sys,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# Dracula's text is read from the uncommitted data/raw cache (scripts/fetch.py).
HAVE_TEXT=(ROOT/'data/raw/dracula.txt').exists() or (ROOT/'data/evidence/dracula.txt').exists()
NEED='data/raw/dracula.txt absent; run scripts/fetch.py'
class Findings(unittest.TestCase):
 def test_source_conflict(self):
  d=json.loads((ROOT/'data/evidence/met-834275.json').read_text())
  self.assertIn('nemes tail (b)',d['title']);self.assertIn('beard (b)',d['dimensions'])
 def test_reinstatement_link_absence(self):
  original=json.loads((ROOT/'data/evidence/crossref-000443123.json').read_text())['message']
  self.assertEqual([x['DOI'] for x in original['updated-by']],['10.33594/000000268'])
  correction=json.loads((ROOT/'data/evidence/crossref-000000297.json').read_text())['message'];self.assertNotIn('update-to',correction)
 @unittest.skipUnless(HAVE_TEXT,NEED)
 def test_dates(self):
  a=json.loads((ROOT/'docs/audit.json').read_text());d=(ROOT/'data/raw/dracula.txt').read_text()
  for e in a['date_entries']:self.assertTrue(d[e['offset']:].lstrip().startswith(e['heading'].lstrip()))
  self.assertEqual((datetime.date(2001,8,1)-datetime.date(2001,6,5)).days,a['backward_jumps'][0]['days'])
  self.assertEqual(len(a['date_entries']),173)
 def test_no_repeated_intro(self):
  html=(ROOT/'docs/index.html').read_text();self.assertNotIn('eyebrow',html);self.assertNotIn('Old data.',html)
 @unittest.skipUnless(HAVE_TEXT,NEED)
 def test_output_and_repeat(self):
  p=ROOT/'docs/findings.json';before=p.read_bytes();d=json.loads(before)
  self.assertEqual(len(d['findings']),5)
  for f in d['findings']:
   self.assertLessEqual(len(f['summary'].split()),65);self.assertTrue(f['image']);self.assertGreater(len(f['sources']),1)
  subprocess.run([sys.executable,'scripts/investigate.py'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL);self.assertEqual(before,p.read_bytes())
if __name__=='__main__':unittest.main()

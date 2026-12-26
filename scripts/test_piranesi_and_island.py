"""Offline receipt tests. Optional live independent pixel checks use --live."""
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import struct
from copy import deepcopy
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
import zlib

try:
    import numpy as np
    import scipy
    from PIL import Image
except ImportError:
    np = None
else:
    import etching_edges as e
    import island_quality as q
    import island_holdout as s

DATA = Path(__file__).resolve().parents[1]/'data/research'
LIVE = '--live' in sys.argv
if LIVE:
    sys.argv.remove('--live')


def load(name):
    return json.loads((DATA/(name+'.json')).read_text())


def bits(receipt):
    raw = zlib.decompress(base64.b64decode(receipt['packed'],validate=True))
    if len(raw)!=32768 or hashlib.sha256(raw).hexdigest()!=receipt.get('mask_sha256',receipt.get('sha256')):
        raise ValueError('bitset drift')
    return {8*i+j for i,x in enumerate(raw) if x for j in range(8) if x & (128>>j)}


class IndependentCounts(unittest.TestCase):
    def test_public_pages(self):
        import holdout_pages as pages
        for path,text in pages.build():
            self.assertEqual(path.read_text(),text)
            self.assertIn(path.name,(pages.DOCS/'index.html').read_text())
            self.assertIn(path.name,(pages.DOCS/'navigation.js').read_text())
        pairs = pages.rankings(load('etching-edges')['uneven'])
        self.assertEqual(Counter((ok,kept) for v,a,b,ok,kept in pairs),
                         {(True,True):4,(True,False):27,(False,False):7})
        self.assertEqual(sum(a[0]!=b[0] for _,a,b,ok,_ in pairs if not ok),6)
        self.assertAlmostEqual(max(v for v,a,b,ok,_ in pairs if not ok),17.47,places=2)
        self.assertAlmostEqual(max(v for v,a,b,ok,k in pairs if ok and not k),19.86,places=2)

    def test_receipt_integrity(self):
        # Byte checks include source locators, dates, quality flags and class histograms.
        expected = {
            'etching-edges':'1608df4db69c7b8db49a21c75deb23c7a8cf9cbfec81cb69c5657c5149d48c6e',
            'island-adjacent':'009475d09c22b063870daedaba42c74611c59eaade7e602b9ef57882938e4db4',
            'island-holdout':'bb922a9b97f06a91ac6477d6de0e46ae9bbbc767e816de9b9af7507e96f95aa5',
            'island-quality':'998ecd8674d50a02a32facd63578f9aca1aaa35eb313a60c656a3c5bbf7b6a18'
        }
        for name,digest in expected.items():
            self.assertEqual(hashlib.sha256((DATA/(name+'.json')).read_bytes()).hexdigest(),digest)
        for name in ('island-adjacent','island-quality'):
            for r in load(name)['records']:
                self.assertNotIn('?',r['url'])
                self.assertIn(r['day'].replace('-',''),r['id'])
                self.assertIn(r['id'][:-6],r['url'])

    def test_calendar(self):
        for file in ('island-quality','island-adjacent'):
            d = load(file)
            records = d['records']
            if file=='island-adjacent':
                records = records + load('island-quality')['records']
            for layer in ('footprint','center','neighbors'):
                days = {}
                for r in records:
                    days.setdefault(r['day'],set()).update(bits(r[layer]))
                count = Counter(i for v in days.values() for i in v)
                target = d['results'][layer]
                self.assertEqual(len(count),target['once'])
                self.assertEqual(sum(n>=2 for n in count.values()),target['twice'])
                for day,mask in days.items():
                    self.assertEqual(sum(n-(i in mask)>=2 for i,n in count.items()),target['without'][day])
                self.assertEqual(min(target['without'].values()),target['worst'])
            self.assertFalse(d['results']['passed'])

    def test_earlier_sentinel_ceiling(self):
        audit, = [a for a in load('robert-classes')['audits'] if a['year']==2023]
        season, = [a for a in load('robert-summer')['sources'] if a['year']==2023]
        scenes = season['scenes'] + audit['additional']
        classes = audit['classes_on_reference']
        self.assertEqual(len(scenes),27)
        self.assertEqual({t['id'] for t in scenes},set(classes))
        days = Counter()
        for scene in scenes:
            day = scene['time'][:10]
            self.assertTrue(scene['time'].endswith('Z'))
            self.assertIn('_21EUL_'+day.replace('-','')+'_',scene['id'])
            hist = classes[scene['id']]
            self.assertEqual((len(hist),sum(hist)),(12,2735))
            days[day] += sum(hist[k] for k in (2,4,5,7))
        self.assertEqual(len(days),27)
        self.assertEqual(+days,{'2023-01-16':3,'2023-02-19':1})
        # Every repeat requires a hit outside the busiest UTC date.
        self.assertEqual(sum(days.values())-max(days.values()),1)

    def test_february_omission(self):
        records = load('island-quality')['records'] + load('island-adjacent')['records']
        for layer,total,remaining in [('neighbors',510,61),('center',1491,310)]:
            days = {}
            for row in records:
                days.setdefault(row['day'],set()).update(bits(row[layer]))
            def repeated(exclude=None):
                hits = Counter(i for day,mask in days.items() if day!=exclude for i in mask)
                return sum(n>=2 for n in hits.values())
            self.assertEqual(repeated(),total)
            self.assertEqual(min((repeated(day),day) for day in days),(remaining,'2026-02-02'))

    def test_review_caveats(self):
        docs = DATA.parents[1]/'docs'
        report = (DATA/'etching-island-results-2026-12-26.md').read_text()
        for text in (report,(docs/'piranesi.html').read_text()):
            self.assertIn('Trimming and half-turns changed together',text)
        for text in (report,(docs/'island-dates.html').read_text()):
            for marker in ('robert-classes.json','At most one cell','upper confidence bits (8–15)',
                           'February 2','310','61'):
                self.assertIn(marker,text)
        self.assertNotIn('usable',(docs/'island-dates.html').read_text())

    def test_sentinel(self):
        src = load('island-holdout')
        prior = load('robert-summer')['sources'][-1]
        annual = []
        for source in (prior,src['source']):
            days = {}
            for scene in source['scenes']:
                if scene['time'][5:7]<'03':
                    days.setdefault(scene['time'][:10],set()).update(bits(scene))
            annual.append({k for k,v in Counter(i for day in days.values() for i in day).items() if v>=2})
        for p,row in zip(load('robert-reference-masks')['placements'],src['results']['placements']):
            ref = bits(p['thresholds'][0])
            self.assertEqual([len(a&ref) for a in annual],row['repeated'])
            self.assertEqual(len(annual[0]&annual[1]&ref),row['both'])
        self.assertEqual(sum(sum(r['classes']) for r in src['source']['scenes']),46495)


@unittest.skipUnless(np is not None,'requires pixel environment')
class Edges(unittest.TestCase):
    def test_recount(self):
        d = e.verify(load('etching-edges'))
        for pool in ('even','uneven'):
            t = d[pool]
            for name in ('fixed','search'):
                values = np.frombuffer(zlib.decompress(base64.b64decode(t['scores'][name]['data'])),'<u4')
                self.assertEqual(len(values),12640)
                # Independently number each boundary by original sheet and cut.
                physical = [(obj,k+(side^turn)) for obj,k,_,_,turn in t['key'] for side in (0,1)]
                self.assertEqual(Counter(Counter(physical).values()),{1:48,2:56})
                costs = [[] for _ in physical]
                idx = 0
                for i in range(160):
                    for j in range(i+1,160):
                        if i//2!=j//2:
                            v = int(values[idx])
                            costs[i].append((v,j))
                            costs[j].append((v,i))
                            idx += 1
                self.assertEqual(idx,len(values))
                best = [sorted(v)[:2] for v in costs]
                mutual,strict = [],[]
                for i,((x,j),(r,_)) in enumerate(best):
                    if j>i and best[j][0][1]==i and x<min(r,best[j][1][0]):
                        mutual.append([i,j])
                        if x*5<4*min(r,best[j][1][0]) and not any(t['scores']['flat'][k] for k in (i,j)):
                            strict.append([i,j])
                out = t['results'][name]
                self.assertEqual(out['mutual_correct'],sum(physical[i]==physical[j] for i,j in mutual))
                self.assertEqual(len(mutual),out['mutual'])
                self.assertEqual(strict,out['accepted'])  # no cycles on these inputs
                self.assertEqual(len({i for p in strict for i in p}),2*len(strict))
                self.assertEqual(out['hits'],sum(physical[i]==physical[j] for i,j in strict))
                self.assertFalse(out['passed'])

    def test_reject_cycle_and_double_link(self):
        self.assertEqual(e.prune([(0,2),(1,3),(4,6)]),[(4,6)])
        self.assertEqual(e.prune([(0,2),(3,4),(5,1)]),[])
        with self.assertRaises(ValueError):
            e.prune([(0,2),(0,4)])

    def test_ties_and_exact_margin(self):
        m = np.full((6,6),1000)
        m[0,2]=m[2,0]=80
        m[0,4]=m[4,0]=100
        self.assertEqual(e.decide(m,[False]*6)[2],[])
        m[0,2]=m[2,0]=79
        self.assertEqual(e.decide(m,[False]*6)[2],[(0,2)])
        self.assertEqual(e.decide(m,[True]*6)[2],[])
        m[0,4]=m[4,0]=79
        self.assertEqual(e.decide(m,[False]*6)[0],[])

    def test_integrity(self):
        for damage in ('cost','key','duplicate'):
            d = load('etching-edges')
            if damage=='cost':
                d['uneven']['scores']['fixed']['sha256'] = '0'*64
            elif damage=='key':
                d['uneven']['key'][0][-1]^=1
            else:
                d['sources'][1]['sha256']=d['sources'][0]['sha256']
            with self.assertRaises(ValueError):
                e.verify(d)

    @unittest.skipUnless(LIVE,'network opt-in')
    def test_every_offset(self):
        data = load('etching-edges')
        pages,_ = e.acquire()
        for mode in ('even','uneven'):
            strips,key = e.pieces(pages,mode=='uneven')
            self.assertEqual(key,data[mode]['key'])
            receipt = data[mode]['scores']
            # Independent direct absolute differences for both anchored spans.
            edges = [a for im in strips for a in (im[::-1,0],im[:,-1])]
            a,b = e.candidates(80)
            bank = np.stack([x[len(x)//2-166:len(x)//2+166] for x in edges]).astype('i2')
            costs = []
            for shift in range(-16,17):
                center = bank[:,16:316]
                other = bank[:,16+shift:316+shift][:,::-1]
                costs.append(abs(center[a]-other[b]).sum(axis=1)+abs(center[b]-other[a]).sum(axis=1))
            scores = np.stack(costs)
            for name,t,expect in [('fixed','<u4',scores[16]),('search','<u4',scores.min(axis=0)),
                                  ('offset','i1',scores.argmin(axis=0)-16)]:
                np.testing.assert_array_equal(e.decode(receipt[name],t,12640),expect)


def snyder(lon,lat,origin):
    # Independent USGS Snyder TM expansion through sixth order (degrees in).
    f = 1/298.257223563
    ecc = f*(2-f)
    phi = np.deg2rad(lat)
    a = np.deg2rad(lon-origin)*np.cos(phi)
    t = np.tan(phi)**2
    c = ecc/(1-ecc)*np.cos(phi)**2
    n = 6378137/np.sqrt(1-ecc*np.sin(phi)**2)
    m = 6378137*((1-ecc/4-3*ecc**2/64-5*ecc**3/256)*phi
        -(3*ecc/8+3*ecc**2/32+45*ecc**3/1024)*np.sin(2*phi)
        +(15*ecc**2/256+45*ecc**3/1024)*np.sin(4*phi)-35*ecc**3/3072*np.sin(6*phi))
    x = 500000+.9996*n*(a+(1-t+c)*a**3/6+(5-18*t+t*t+72*c-58*ecc/(1-ecc))*a**5/120)
    y = .9996*(m+n*np.tan(phi)*(a*a/2+(5-t+9*c+4*c*c)*a**4/24+
                             (61-58*t+t*t+600*c-330*ecc/(1-ecc))*a**6/720))
    return x,y


@unittest.skipUnless(np is not None,'requires pixel environment')
class Quality(unittest.TestCase):
    def test_adjacent_projection(self):
        for lon in np.linspace(-59.8,-59.3,7):
            for lat in np.linspace(-62.5,-62.2,5):
                original = snyder(lon,lat,-57)
                adjacent = q.adjacent_zone(*original)
                np.testing.assert_allclose(adjacent,snyder(lon,lat,-63),atol=.01,rtol=0)
                np.testing.assert_allclose(q.adjacent_zone(*adjacent,reverse=True),original,atol=.0001,rtol=0)

    @unittest.skipUnless(LIVE,'network opt-in')
    def test_original_sentinel_blocks(self):
        rows = load('island-holdout')['source']['scenes']
        ref = s.inputs()[1][0][1] > 0
        with ThreadPoolExecutor(3) as pool:
            for r,grid in zip(rows,pool.map(s.audit_block,rows)):
                self.assertEqual(np.bincount(grid[ref],minlength=12).tolist(),r['classes'])

    @unittest.skipUnless(LIVE,'network opt-in')
    def test_original_quality_bytes(self):
        # Independent inverse via local linearization of the Snyder series.
        # Rebuild three layers with direct pixel addressing and separate flag logic.
        rr,cc = np.nonzero(s.inputs()[1][0][1])
        east,up = 361450+20*cc,3089750-20*rr-10000000
        lon,lat = np.full(len(rr),-59.6),np.full(len(rr),-62.4)
        for _ in range(8):
            a,b = snyder(lon,lat,-57)
            lon += (east-a)/52000
            lat += (up-b)/111000
        np.testing.assert_allclose(snyder(lon,lat,-57),(east,up),rtol=0,atol=.001)
        reader = q.open_reader()

        def check(args):
            r,x,y = args
            header = reader(r['url'],0,16384)
            self.assertEqual(hashlib.sha256(header).hexdigest(),r['header_sha256'])
            chunks = {}
            for block in r['blocks']:
                raw = reader(r['url'],block['start'],block['size'])
                self.assertEqual(hashlib.sha256(raw).hexdigest(),block['sha256'])
                chunks[block['index']] = zlib.decompress(raw)
            height,width = r['shape']
            west,north = r['transform'][2::3]
            def sample(i,j):
                if not 0<=i<height or not 0<=j<width:
                    return 1
                tile = (i//256)*((width+255)//256)+j//256
                return struct.unpack_from('<H',chunks[tile],2*((i%256)*256+j%256))[0]
            def good(value):
                return bool(value&64) and not value&(1|2|4|8|16|32|128)
            footprint,center,neighbors,pixels = set(),set(),set(),set()
            rows,cols = np.floor((north-y)/30).astype(int),np.floor((x-west)/30).astype(int)
            for k,i,j in zip(rr*512+cc,rows,cols):
                v = sample(i,j)
                if not v&1:
                    footprint.add(k)
                if good(v):
                    pixels.add((i,j))
                    center.add(k)
                    if all(good(sample(i+dy,j+dx)) for dx in (-1,0,1) for dy in (-1,0,1)):
                        neighbors.add(k)
            for label,layer in zip(('footprint','center','neighbors'),(footprint,center,neighbors)):
                self.assertEqual(layer,bits(r[label]),r['id'])
            self.assertEqual(len(pixels),r['unique_clear_pixels'])

        with ThreadPoolExecutor(2) as pool:
            for filename,xy in [('island-quality',(east,up)),('island-adjacent',snyder(lon,lat,-63))]:
                list(pool.map(check,[(r,*xy) for r in load(filename)['records']]))

    def test_masks_and_windows(self):
        d = load('island-holdout')
        self.assertEqual(s.analyze(d['source']),d['results'])
        wrong = deepcopy(d['source'])
        wrong['scenes'][0]['time']='2026-03-01T00:00:00Z'
        with self.assertRaises(ValueError):
            s.analyze(wrong)
        mask = np.ones((3,3),bool)
        check = s.overlap([{'a':mask,'b':mask},{'c':mask,'d':mask}],mask)
        self.assertEqual((check['both'],check['worst']),(9,0))

    def test_qa_and_same_day_union(self):
        self.assertEqual(np.flatnonzero(q.clear(np.arange(256))).tolist(),[64])
        # Every setting of the upper confidence bits must leave the rule unchanged.
        self.assertEqual(np.flatnonzero(q.clear(np.arange(65536))).tolist(),
                         list(range(64,65536,256)))
        m = np.ones((512,512),bool)
        r = {k:q.pack(np.packbits(m)) for k in ('footprint','center','neighbors')}
        x = q.analyze([dict(r,day='a'),dict(r,day='a')],m)
        self.assertEqual(x['center']['twice'],0)

    def test_matched_blocks(self):
        hits = np.tile([1,1,10,10,10,0,0,0,0,0],(10,10))
        out = s.matched(hits,hits>=10)
        self.assertEqual(out['blocks'],10)
        self.assertTrue(out['directional'])
        self.assertEqual(out['drop_range_pp'],[100,100])
        self.assertFalse(s.matched(hits,hits>0)['directional'])


if __name__=='__main__':
    unittest.main()

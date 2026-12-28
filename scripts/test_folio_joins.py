"""Offline checks with an independent string-prefix and reverse lookup implementation."""
from collections import Counter
from copy import deepcopy
from itertools import chain
from hashlib import sha256
import random
import re
import unittest

import folio_joins as f


def independent(data,rule):
    # Encode tokens as space-delimited strings. Include a trailing boundary.
    def phrase(s):
        s = ''.join(c if c.isalpha() else ' ' for c in s.casefold())
        return ' '.join(s.split())+' '
    starts,clues,next_page,play = {},{},{},{}
    fifth=set()
    for code,v in data['plays'].items():
        for i,row in enumerate(v['pages']):
            key = row['image']
            play[key] = code
            starts[key] = phrase(row['start'])
            if i%5==4:
                fifth.add(key)
            if i+1<len(v['pages']):
                next_page[key] = v['pages'][i+1]['image']
                if len(row['clues'])==1 and row['clues'][0]:
                    clues[key] = phrase(row['clues'][0])
                    if rule=='first_word':
                        clues[key] = clues[key].split()[0]+' '
    links = [(a,b) for a,w in clues.items() for b,t in starts.items()
             if a!=b and t.startswith(w) and (rule!='same_play' or play[a]==play[b])]
    def select(removed):
        edges = [(a,b) for a,b in links if a not in removed and b not in removed]
        left,right = Counter(a for a,b in edges),Counter(b for a,b in edges)
        return {a:b for a,b in edges if left[a]==1 and (rule=='one_way' or right[b]==1)}
    traps = {}
    for a,b in next_page.items():
        choice = select({b})
        if a in choice:
            traps[a]=choice[a]
    return select(set()),traps,select(fifth)


class Folio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = f.load()
        cls.p,cls.t,cls.h = f.corpus(cls.d)
        cls.r = f.analyze(cls.d,'mutual')

    def test_corpus(self):
        self.assertEqual([len(self.d['plays'][k]['pages']) for k in f.TITLES],[20,18,23,27,21,31])
        self.assertEqual((len(self.p),len(self.t),len(self.h)),(140,134,26))
        self.assertEqual(len(self.t.keys() & self.h),25)
        self.assertEqual(sum(x['bytes'] for x in self.d['plays'].values()),2509786)
        self.assertNotIn('[Act',self.p[33]['start'])
        self.assertEqual(self.p[751]['clues'],['Mcab.'])
        self.assertEqual(self.p[23]['clues'],[])
        self.assertEqual(self.p[770]['clues'],['Mad'])
        self.assertEqual(sum(bool(''.join(self.p[i]['clues'])) for i in self.t),129)
        self.assertEqual(sum(j in self.r['options'][i] for i,j in self.t.items()),111)
        self.assertEqual(max(len(f.tokens(c)) for p in self.p.values() for c in p['clues']),3)
        self.assertTrue(all(len(f.tokens(p['start']))>=3 for i,p in self.p.items() if i!=20))

    def test_independent_all_rules(self):
        for name in f.RULES:
            r=f.analyze(self.d,name)
            self.assertEqual(independent(self.d,name),(r['matches'],r['traps'],r['reduced']))
            self.assertFalse(r['passed'])

    def test_primary(self):
        self.assertEqual(self.r['intact'],dict(total=134,correct=56,wrong=0,abstain=78))
        self.assertEqual(self.r['traps'],{754:752,779:24})
        self.assertEqual(self.r['retained'],dict(total=83,correct=31,wrong=0,abstain=52))
        self.assertEqual(self.r['stranded'],dict(total=26,correct=0,wrong=1,abstain=25))
        self.assertEqual({i:j for i,j in self.r['reduced'].items() if self.t[i]!=j},{754:752})
        self.assertEqual(self.r['matches'][22],23)
        self.assertEqual(len(self.r['options'][766]),5)
        self.assertEqual(len(set(self.r['matches'].values())),56)

    def test_order_and_number_mask(self):
        order=list(self.p)
        random.Random(725).shuffle(order)
        aliases={i:'card'+str(n) for n,i in enumerate(order)}
        cards={aliases[i]:{'start':self.p[i]['start'],'clues':self.p[i]['clues']} for i in order}
        senders=[aliases[i] for i in order if i in self.t]
        out=f.decide(f.graph(cards,senders,'mutual'),set(),True)
        self.assertEqual(out,{aliases[a]:aliases[b] for a,b in self.r['matches'].items()})

    def test_rival_even_if_ambiguous(self):
        g={1:{3,4},2:{3}}
        self.assertEqual(f.decide(g,set(),True),{})
        self.assertEqual(f.decide(g,{1},True),{2:3})
        self.assertEqual(f.decide(g,{4},True),{})

    def test_alternatives(self):
        for rule,right,wrong in [('first_word',55,3),('one_way',59,12),('same_play',90,2)]:
            r=f.analyze(self.d,rule)
            self.assertEqual((r['intact']['correct'],r['intact']['wrong'],r['missing']['wrong']),
                             (right,0,wrong))

    def test_diagnostics_keep_original(self):
        snapshot=deepcopy(self.d)
        self.assertEqual(f.diagnostic(self.d,[23])['traps'],{754:752})
        self.assertEqual(f.diagnostic(self.d,[751])['traps'],{779:24})
        both=f.diagnostic(self.d,[23,751])
        self.assertFalse(both['passed'])
        self.assertEqual(both['traps'],{})
        self.assertEqual(both['intact'],self.r['intact'])
        self.assertEqual((both['retained']['correct'],both['stranded']['wrong']),(30,0))
        no_blank=f.diagnostic(self.d,skip_catalogue=True)
        self.assertEqual(no_blank['intact']['total'],133)
        self.assertEqual(no_blank['traps'],self.r['traps'])
        self.assertEqual(self.d,snapshot)

    def test_scan_coverage(self):
        receipt=f.scans()
        x=f.numbering(self.d,receipt)
        self.assertEqual(x['numeric_pairs'],133)
        self.assertEqual(len(x['breaks']),8)
        self.assertEqual([r['images'] for r in x['breaks'] if r['scan']!=r['xml']],[[25,26],[26,27]])
        self.assertEqual(len(set(chain.from_iterable(r['images'] for r in x['breaks']))),13)
        for label,s in receipt['checks'].items():
            self.assertRegex(s['sha256'],'^[a-f0-9]{64}$')
            self.assertRegex(s['link'],r'^https://(iiif.bodleian.ox.ac.uk/iiif/image|bookreader.folger.edu/STC22273Fo1No68)/')

    def test_image_hash_gate(self):
        def receipt(raw):
            return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
        entry = dict(receipt(b'first'),label='sample',alternate=receipt(b'other'))
        self.assertEqual(f.image_version(entry,b'first'),'initial')
        self.assertEqual(f.image_version(entry,b'other'),'alternate')
        with self.assertRaises(ValueError):
            f.image_version(entry,b'third')
        scan = f.scans()['checks']['751folger']
        self.assertNotEqual(scan['sha256'],scan['alternate']['sha256'])
        self.assertEqual(scan['read'],scan['alternate']['read'])

    def test_tei_original_and_missing(self):
        raw=b'''<TEI><availability><ref target="https://creativecommons.org/licenses/by/3.0/"/></availability>
        <body><pb facs="FFimg:axc0001-0.jpg"/><fw type="rh">Ignore</fw>
        <head type="supplied">Invented</head><speaker>King.</speaker><l><c>T</c>ake</l>
        <fw type="catchword"><choice><orig>Mcab.</orig><corr>Macb.</corr></choice></fw>
        <pb facs="FFimg:axc0002-0.jpg"/><fw type="catchword"><gap/></fw></body></TEI>'''
        a,b=f.extract(raw)
        self.assertEqual((a['start'],a['clues'],b['clues']),('King. Take',['Mcab.'],['']))
        with self.assertRaises(ValueError):
            f.extract(raw.replace(b'axc0002',b'axc0001'))

    def test_page(self):
        html=(f.ROOT/'docs/folio-joins.html').read_text()
        self.assertIn(f.exhibit(self.d),html)
        self.assertNotRegex(html,'<img|<iframe|data:image|href="@')
        for link in re.findall('href="(https://(?:iiif.bodleian.ox.ac.uk/iiif/image|bookreader.folger.edu)/[^"]+)"',html):
            self.assertIn(link,[s['link'] for s in f.scans()['checks'].values()])
        self.assertIn('The method failed',html)


if __name__=='__main__':
    unittest.main()

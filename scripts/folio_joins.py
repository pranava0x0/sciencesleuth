"""Match printed catchwords to openings. Python 3.9+, stdlib. Offline by default."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/research'
FILE = DATA/'folio-joins.json'
PLAN = '8e7d46ee5efda98e58999ef3c98d866033844f618c3450a3932332bdeeecd477'
BOOK = 'https://firstfolio.bodleian.ox.ac.uk/'
MANIFEST = 'https://iiif.bodleian.ox.ac.uk/iiif/manifest/390fd0e8-9eae-475d-9564-ed916ab9035c.json'
TITLES = dict(tem='The Tempest', mnd='A Midsummer Night’s Dream', r2='Richard II',
              h5='Henry V', mac='Macbeth', ham='Hamlet')
RULES = ('mutual', 'one_way', 'first_word', 'same_play')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def get(url, limit):
    with urlopen(url, timeout=20) as r:
        require(r.status==200 and r.url==url, 'source redirect or status')
        raw = r.read(limit+1)
    require(0<len(raw)<=limit, 'source length')
    return raw


def tokens(text):
    return re.findall(r'[^\W\d_]+', text.casefold())


def extract(raw):
    root = ET.fromstring(raw)
    for e in root.iter():
        e.tag = e.tag.split('}')[-1]
    require(any('creativecommons.org/licenses/by/3.0/' in a.get('target','')
                for a in root.findall('.//availability//ref')), 'license')
    pages, parts = [], []

    def flush():
        if pages:
            pages[-1]['start'] = ' '.join(''.join(parts).split()[:12])
        parts.clear()

    def visit(e):
        tag, kind = e.tag,e.get('type')
        if tag == 'pb':
            flush()
            m = re.fullmatch(r'FFimg:axc(\d{4})-0\.jpg',e.attrib['facs'])
            require(m, 'unknown image label')
            pages.append(dict(image=int(m[1]),xml_number=e.get('n'),clues=[]))
            return
        if tag == 'fw':
            if kind=='catchword':
                other = []
                content(e, other)
                pages[-1]['clues'].append(' '.join(''.join(other).split()))
            return
        content(e,parts)

    def content(e, dest):
        # One editorial head in The Tempest is marked 'suppied'.
        if e.tag=='head' and e.get('type')=='suppied':
            return
        if e.tag in ('note','supplied','reg','expan','corr','add') or e.get('type')=='supplied':
            return
        block = e.tag in ('l','p','head','stage','speaker','lb','cb','item','trailer','gap')
        if block:
            dest.append(' ')
        dest.append(e.text or '')
        for c in e:
            if dest is parts:
                visit(c)
            else:
                content(c,dest)
            dest.append(c.tail or '')
        if block:
            dest.append(' ')

    visit(root.find('.//body'))
    flush()
    ids = [p['image'] for p in pages]
    require(ids==list(range(ids[0],ids[-1]+1)), 'image sequence')
    return pages


def fetch():
    data = dict(source='The Bodleian First Folio: digital facsimile of the First Folio of Shakespeare’s plays, Bodleian Arch. G c.7.',
                url=BOOK, license='https://creativecommons.org/licenses/by/3.0/',
                accessed='2026-12-27', plan_sha256=PLAN,
                adaptation='Selected opening and catchword text, original readings, standardized spacing. Image IDs from page breaks. Page labels from the XML n attribute, not verified print readings.',
                plays={})
    for code,title in TITLES.items():
        url = BOOK+'download/xml/F-'+code+'.xml'
        raw = get(url,650000)
        pages = extract(raw)
        data['plays'][code] = dict(title=title,url=url,bytes=len(raw),sha256=sha256(raw).hexdigest(),pages=pages)
    return data


def corpus(data):
    pages, truth, fifths = {}, {}, set()
    for code in TITLES:
        prev = None
        for n,p in enumerate(data['plays'][code]['pages'],1):
            i = p['image']
            require(i not in pages, 'reused image')
            pages[i] = dict(p,play=code)
            if prev is not None:
                truth[prev] = i
            if not n%5:
                fifths.add(i)
            prev = i
    return pages,truth,fifths


def graph(pages,senders,rule):
    """IDs for equality only. The scoring inputs contain no sequential information."""
    require(rule in RULES, 'rule')
    starts = {i:tokens(p['start']) for i,p in pages.items()}
    edges = {}
    for i in senders:
        p = pages[i]
        clue = tokens(p['clues'][0]) if len(p['clues'])==1 else []
        if rule=='first_word':
            clue = clue[:1]
        edges[i] = {j for j,s in starts.items() if i!=j and clue and s[:len(clue)]==clue
                    and (rule!='same_play' or p['play']==pages[j]['play'])}
    return edges


def decide(edges,removed,mutual):
    options = {i:js-removed for i,js in edges.items() if i not in removed}
    indegree = Counter(j for js in options.values() for j in js)
    picks = {}
    for i,js in options.items():
        if len(js)==1:
            j, = js
            if not mutual or indegree[j]==1:
                picks[i] = j
    return picks


def tally(truth,picks):
    hits = sum(picks.get(i)==j for i,j in truth.items())
    n = sum(i in picks for i in truth)
    return dict(total=len(truth),correct=hits,wrong=n-hits,abstain=len(truth)-n)


def analyze(data,rule):
    pages,truth,fifths = corpus(data)
    edges = graph(pages,truth.keys(),rule)
    mutual = rule!='one_way'
    picks = decide(edges,set(),mutual)
    traps = {}
    for i,j in truth.items():
        orphan = decide(edges,{j},mutual)
        if i in orphan:
            traps[i] = orphan[i]
    reduced = decide(edges,fifths,mutual)
    left = {i:j for i,j in truth.items() if i not in fifths and j not in fifths}
    lost = {i:j for i,j in truth.items() if i not in fifths and j in fifths}
    a,b,c,d = tally(truth,picks),tally(truth,traps),tally(left,reduced),tally(lost,reduced)
    passed = (2*a['correct']>=a['total'] and 2*c['correct']>=c['total']
              and not any(x['wrong'] for x in (a,b,c,d)))
    return dict(intact=a,missing=b,retained=c,stranded=d,passed=passed,
                matches=picks,traps=traps,reduced=reduced,options={i:sorted(v) for i,v in edges.items()})


def load():
    require(sha256((DATA/'folio-joins-plan.md').read_bytes()).hexdigest()==PLAN, 'plan changed')
    raw = FILE.read_bytes()
    require(sha256(raw).hexdigest()=='11286a7abecb06798d1bbcd778acff4c4b9295767cedebcf46446fc82c749a0a',
            'source receipt changed')
    return json.loads(raw)


def scans():
    raw = (DATA/'folio-joins-scans.json').read_bytes()
    require(sha256(raw).hexdigest()=='1ff2578b05de68f4bb4c5f5e550111b620b1e9431d6b433b78779450e4a2935e',
            'image receipt changed')
    return json.loads(raw)


def check_manifest(receipt):
    raw = get(MANIFEST,1600000)
    require(sha256(raw).hexdigest()==receipt['manifest_sha256'],'manifest changed')
    entries = json.loads(raw)['sequences'][0]['canvases']
    for s in receipt['checks'].values():
        if s['area']=='folger':
            continue
        canvas = entries[s['i']-1]
        base = canvas['images'][0]['resource']['@id']
        require(s['link'].startswith(base+'/') and s['label']==canvas['label'], 'scan mismatch')


def image_version(s, raw):
    digest = sha256(raw).hexdigest()
    for label,entry in [('initial',s),('alternate',s.get('alternate'))]:
        if entry and len(raw)==entry['bytes'] and digest==entry['sha256']:
            return label
    raise ValueError('Unrecognized image response for '+s['label']+' SHA-256 '+digest)


def check_images(receipt):
    # Optional individual image recheck. Bookreader JPEGs stay in memory.
    import subprocess
    for key,s in receipt['checks'].items():
        raw = subprocess.check_output(['curl','--fail','--silent','--show-error',
                                       '--max-time','25','--max-filesize','3000000',s['link']])
        version = image_version(s,raw)
        if 'alternate' in s:
            import sys
            print(key,version,sha256(raw).hexdigest(),file=sys.stderr)


def numbering(data, receipt):
    pages,truth,_ = corpus(data)
    labels = {i:int(p['xml_number']) for i,p in pages.items() if p['xml_number']}
    reads = {s['i']:int(s['read']) for s in receipt['checks'].values() if s['area'] in ('num','top')}
    pairs = [(i,j) for i,j in truth.items() if i in labels and j in labels]
    breaks = [(i,j) for i,j in pairs if labels[j]!=labels[i]+1]
    return dict(numeric_pairs=len(pairs), breaks=[
        dict(images=[i,j], xml=[labels[i],labels[j]], scan=[reads[i],reads[j]]) for i,j in breaks])


def diagnostic(data, switch=(), skip_catalogue=False):
    # Counterfactuals on a separate copy. Never used by the planned analysis.
    altered = deepcopy(data)
    replacements = {23:'Which',751:'Macb.'}
    for play in altered['plays'].values():
        for p in play['pages']:
            if p['image'] in switch:
                p['clues'] = [replacements[p['image']]]
    if skip_catalogue:
        first = altered['plays']['tem']['pages'].pop(0)
        require(first['image']==20 and not first['start'], 'catalogue')
    return analyze(altered,'mutual')


def compact(result):
    return {k:v for k,v in result.items() if k not in ('options','matches','reduced')}


def exhibit(data):
    pages,truth,_ = corpus(data)
    r = analyze(data,'mutual')
    out = {}
    for i,other in [(754,751),(779,23)]:
        wrong = r['traps'][i]
        before = diagnostic(data,[other])
        require(i not in r['matches'] and i not in before['traps'], 'unexpected outcome')
        require(truth[other]==wrong and set(r['options'][i])=={wrong,truth[i]}, 'competition')
        out[i] = dict(clue=pages[i]['clues'][0],competitor=other,
                      rival=' '.join(pages[other]['clues']),right=truth[i],wrong=wrong,
                      openings={k:' '.join(pages[k]['start'].split()[:6]) for k in r['options'][i]})
    return json.dumps(out,ensure_ascii=False,separators=(',',':'))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Verify six XML files and IIIF manifest')
    parser.add_argument('--images',action='store_true',help='Also retrieve the individual scan views with curl')
    parser.add_argument('--full',action='store_true',help='Include candidate sets and selected joins')
    parser.add_argument('--exhibit',action='store_true',help='Print the exact embedded JSON')
    args = parser.parse_args()
    data,receipt = load(),scans()
    if args.live or args.images:
        require(fetch()==data,'XML or extraction changed')
        check_manifest(receipt)
    if args.images:
        check_images(receipt)
    if args.exhibit:
        print(exhibit(data))
    else:
        show = (lambda x:x) if args.full else compact
        report = {rule:show(analyze(data,rule)) for rule in RULES}
        report['exploratory'] = dict(numbering=numbering(data,receipt),
            without_catalogue=show(diagnostic(data,skip_catalogue=True)),
            competing_clues={str(k):show(diagnostic(data,k)) for k in [[23],[751],[23,751]]})
        print(json.dumps(report,indent=2))

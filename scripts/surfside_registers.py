"""Reconcile four Surfside reports. Only aggregate results may leave this module's CLI."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT/'data/research/surfside-registers.json'
ARCHIVE = 'https://www.townofsurfsidefl.gov/departments-services/finance/check-registers'
BASE = 'https://www.townofsurfsidefl.gov/docs/default-source/default-document-library/financial-documents/check-registers/2024/'
# Pin the original bytes before reading amounts. Report order also determines the sample.
FILES = (
    ('06-all-check-register-june-1-28-2024.pdf', '1c0446b4b8918fabe07b31e68d547d63ace1b2cf66f6de1d3419096b413a09e8'),
    ('07-all-check-register-july-1-26-2024.pdf', 'ddd7547d1cd858dbdb040ae42c54709f6c9d2827a837df75b83b5df805652287'),
    ('08--all-check-register-august-1-23-2024.pdf', '1955534ae1e83dabe30de312af313e33581b72da4be27c0ca8c4d27d47f76d51'),
    ('08--all-check-register-august-1-30-2024.pdf', '932059bcc22b0400dde086194067635cf594c52fd6f8731294426483882302b8'),
)
WINDOWS = tuple((date(2024,m,1), date(2024,m,end)) for m,end in [(6,28),(7,26),(8,23),(8,30)])


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def cents(s):
    require(re.fullmatch(r'-?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}',s), 'amount format')
    return int(Decimal(s.replace(',',''))*100)


def day(s):
    return datetime.strptime(s,'%m/%d/%Y').date()


@dataclass(frozen=True, repr=False)
class Row:
    bank: str
    number: str
    when: date
    amount: int
    vendor: str
    kind: str
    void: bool

    def overlap_key(self):
        return self.bank,self.number,self.when,self.amount

    def instrument(self):
        return self.bank,self.number


def row(bank,code,dt,kind,discount,amount,number,marker):
    value = cents(amount)
    require(discount=='0.00' and kind in ('Regular','Bank Draft'),'unexpected row')
    require(number.isalnum() and bank and (code.isdigit() or not code),'missing key')
    require(marker==(value==0)==(not code),'void marker disagreement')
    require(kind=='Regular' or value>0,'draft sign')
    return Row(bank,number,day(dt),value,code,kind,marker)


def by_position(raw):
    """MuPDF text spans. Anchor on the date column and compare exact baselines."""
    import pymupdf
    with pymupdf.open(stream=raw,filetype='pdf') as doc:
        entries = []
        bank = None
        for page in list(doc)[:-1]:
            cells = defaultdict(dict)
            markers = []
            for block in page.get_text('dict',flags=pymupdf.TEXTFLAGS_TEXT)['blocks']:
                for line in block.get('lines',[]):
                    for span in line['spans']:
                        x,y = span['origin']
                        if round(x)==98 and span['text'].strip()=='**Void**':
                            markers.append(y)
                        if 90 <= x < 256 or y>735:
                            continue
                        value = span['text'].strip()
                        if x<30 and value.startswith('Bank Code:'):
                            require(bank is None,'multiple bank sections')
                            bank = value.split()[2]
                        cells[round(y,1)][round(x)] = value
            for y,fields in sorted(cells.items()):
                if not re.fullmatch(r'\d{2}/\d{2}/\d{4}',fields.get(257,'')):
                    continue
                amount, = [v for x,v in fields.items() if 480<=x<540]
                entries.append(row(bank,fields.get(19,''),fields[257],fields[314],
                                   fields[456],amount,fields[545],any(abs(y-h)<2 for h in markers)))
        return tuple(entries)


def by_line(raw):
    """pdfminer via pdfplumber. Anchor on number-column characters and parse lines."""
    import pdfplumber
    pattern = re.compile(r'(?:(\d+) )?(\d{2}/\d{2}/\d{4}) (Regular|Bank Draft) (\S+) (\S+) (\w+)')
    with pdfplumber.open(BytesIO(raw)) as doc:
        pages = doc.pages
        section = pages[0].within_bbox((12,123,185,137)).extract_text()
        require(section.startswith('Bank Code:'),'bank label')
        bank = section.split()[2]
        entries = []
        for page in pages[:-1]:
            tops = {round(c['top'],2) for c in page.chars if 544<c['x0']<546
                    and 61<c['top']<730 and 'Bold' not in c['fontname']}
            body = page.filter(lambda c: c['object_type']=='char' and
                               round(c['top'],2) in tops and (c['x0']<90 or c['x0']>256))
            lines = body.extract_text(x_tolerance=1,y_tolerance=.25).splitlines()
            require(len(lines)==len(tops),'line mismatch')
            for line,top in zip(lines,sorted(tops)):
                match = pattern.fullmatch(line)
                require(match is not None,'line shape')
                code,dt,kind,disc,amount,number = match.groups()
                marker = False
                if not code:
                    marker = page.crop((96,top,140,top+11)).extract_text().strip()=='**Void**'
                entries.append(row(bank,code or '',dt,kind,disc,amount,number,marker))
        dates = []
        for i,page in enumerate(pages):
            box = (428,68,601,94) if i==0 else (463,33,603,50)
            dates.append(tuple(map(day,re.findall(r'\d{2}/\d{2}/\d{4}',page.within_bbox(box).extract_text()))))
        require(len(set(dates))==1,'date range changes')
        lines = pages[-1].crop((145,68,475,175)).extract_text(x_tolerance=1).splitlines()[2:]
        labels = ['Regular Checks','Manual Checks','Voided Checks','Bank Drafts',"EFT's",'']
        require(len(lines)==len(labels),'summary shape')
        summary = []
        for line,label in zip(lines,labels):
            require(line.startswith(label),'summary label')
            _,count,discount,amount = line[len(label):].split()
            require(discount=='0.00','nonzero discount')
            summary.append((int(count),cents(amount)))
        return tuple(entries),dates[0],summary,len(pages)


def total(rows):
    return sum(r.amount for r in rows)


def reconcile(rows,window,summary):
    require(all(window[0]<=r.when<=window[1] for r in rows),'outside date window')
    require(len(set(rows))==len(rows),'repeated row identity')
    positive = [r for r in rows if r.amount>0 and r.kind=='Regular']
    drafts = [r for r in rows if r.kind=='Bank Draft']
    negative = [r for r in rows if r.amount<0]
    zeros = [r for r in rows if r.void]
    categories = [positive,[],negative+zeros,drafts,[],rows]
    require([(len(v),total(v)) for v in categories]==summary,'printed payment counts or cents disagree')
    return dict(rows=len(rows),net_cents=total(rows),regular_positive=len(positive),drafts=len(drafts),
                regular_negative=len(negative),negative_cents=total(negative),marked_zero=len(zeros),
                summary_void_count=summary[2][0],summary_void_cents=summary[2][1])


def parse(index,raw):
    name,digest = FILES[index]
    require(sha256(raw).hexdigest()==digest,'source bytes changed')
    entries = by_position(raw)
    second,window,summary,pages = by_line(raw)
    require(entries==second and window==WINDOWS[index],'independent readers or dates disagree')
    return entries,dict(url=BASE+name,sha256=digest,bytes=len(raw),pages=pages,
                        start=window[0].isoformat(),end=window[1].isoformat(),
                        **reconcile(entries,window,summary))


def overlap(short,long):
    # Preserve multiplicity, including signed amounts and zero rows.
    left,right = [Counter(r.overlap_key() for r in sample) for sample in (short,long)]
    cutoff = WINDOWS[2][1]
    prefix = [r for r in long if r.when<=cutoff]
    tail = [r for r in long if r.when>cutoff]
    require(Counter(short)==Counter(prefix),'August prefix mismatch')
    return dict(key_matches=sum((left & right).values()),full_field_matches=len(prefix),
                later_rows=len(tail),later_cents=total(tail),
                reused_numbers=len({r.number for r in tail}&{r.number for r in short}),
                naive_cents=total(short)+total(long),overcount_cents=total(short))


def matches(positive,negative,within_month=False):
    # Never choose arbitrarily between multiple originals or reuse a positive.
    index = {}
    for p in positive:
        require(p.kind=='Regular' and p.amount>0 and p.instrument() not in index,
                'ambiguous positive')
        index[p.instrument()] = p
    used = set()
    pairs = []
    for n in negative:
        require(n.kind=='Regular' and n.amount<0 and n.instrument() not in used,
                'ambiguous negative')
        used.add(n.instrument())
        p = index.get(n.instrument())
        if p and p.vendor==n.vendor and p.amount==-n.amount and p.when<n.when:
            if not within_month or (p.when.year,p.when.month)==(n.when.year,n.when.month):
                pairs.append((p,n))
    return pairs


def repeated(positive):
    groups = defaultdict(list)
    for r in positive:
        groups[r.vendor,r.amount].append(r)
    return {k:g for k,g in groups.items() if len({r.number for r in g})>=2}


def screen(rows):
    pos = [r for r in rows if r.kind=='Regular' and r.amount>0]
    neg = [r for r in rows if r.amount<0]
    require(len({r.number for r in pos})==len(pos),'positive number reused')
    pairs = matches(pos,neg)
    paired = dict(pairs)
    original = repeated(pos)
    remaining = repeated(r for r in pos if r not in paired)
    lost = original.keys()-remaining.keys()
    counts = Counter(sum(p not in paired for p in original[k]) for k in lost)
    removed = [p for k in lost for p in original[k]]
    offsets = [paired[p] for p in removed if p in paired]
    # Exact arithmetic is private. Even combined balances can disclose a check
    # when published with the small groups' sizes. Return counts only.
    require(total(p for p in removed if p not in paired)==total(removed)+total(offsets),
            'eliminated balance')
    def same_day(n):
        return any(p.when==n.when and p.vendor==n.vendor and p.amount==-n.amount
                   and p.number!=n.number for p in pos)
    june_aug = [(p,n) for p,n in pairs if p.when.month==6 and n.when.month==8]
    return dict(rows=len(rows),regular_positive=len(pos),negative=len(neg),
                matched=len(pairs),unmatched=len(neg)-len(pairs),
                june_to_august=len(june_aug),august_other_same_day=sum(same_day(n) for p,n in june_aug),
                before_groups=len(original),after_groups=len(remaining),
                before_checks=sum(map(len,original.values())),after_checks=sum(map(len,remaining.values())),
                after_groups_with_same_date=sum(len(g)!=len({p.when for p in g}) for g in remaining.values()),
                eliminated_groups=len(lost),one_left=counts[1],eliminated_checks=len(removed),
                offset_count=len(offsets))


def controls(rows):
    pos = [p for p in rows if p.kind=='Regular' and p.amount>0]
    neg = [n for n in rows if n.amount<0]
    local = dict(matches(pos,neg,within_month=True))
    across = sum((p.when.year,p.when.month)!=(n.when.year,n.when.month)
                 for p,n in matches(pos,neg))
    loose = [sum(p.vendor==n.vendor and p.amount==-n.amount and p.when<n.when
                 and p.bank==n.bank for p in pos) for n in neg]
    keys = [(p,n) for p in pos for n in neg if p.instrument()==n.instrument() and p.vendor==n.vendor]
    return dict(later_positive_pairs=sum(p.when>n.when and p.amount==-n.amount for p,n in keys),
                one_cent_off_pairs=sum(p.when<n.when and p.amount==-n.amount+1 for p,n in keys),
                ignore_number_pairs=sum(loose),ambiguous_without_number=sum(n>1 for n in loose),
                same_month_matches=len(local),
                groups_after_same_month=len(repeated(p for p in pos if p not in local)),cross_month_matches=across)


def analyze(blobs):
    require(len(blobs)==4,'four reports required')
    parsed = [parse(i,raw) for i,raw in enumerate(blobs)]
    june,july,short,long = (rows for rows,_ in parsed)
    coverage = set()
    for i in (0,1,3):
        start,end = WINDOWS[i]
        coverage.update(start+timedelta(days=t) for t in range((end-start).days+1))
    rows = june+july+long
    require(len(set(rows))==len(rows),'repeated row in analysis sample')
    return dict(archive=ARCHIVE,reports=[info for _,info in parsed],covered_days=len(coverage),
                calendar_days=(date(2024,9,1)-WINDOWS[0][0]).days,entry_days=len({r.when for r in rows}),
                august=overlap(short,long),sample=dict(net_cents=total(rows),**screen(rows)),controls=controls(rows))


def validate(d):
    # Offline arithmetic and provenance checks. Only a live run verifies row identities.
    require(set(d)==set('archive reports covered_days calendar_days entry_days august sample controls'.split()),
            'unexpected receipt fields')
    def fields(part,names):
        require(set(part)==set(names.split()) and all(type(v) is int for v in part.values()),
                'unexpected public fields')
    fields(d['sample'], 'rows net_cents regular_positive negative matched unmatched june_to_august '
           'august_other_same_day before_groups after_groups before_checks after_checks '
           'after_groups_with_same_date eliminated_groups one_left eliminated_checks offset_count')
    fields(d['controls'], 'later_positive_pairs one_cent_off_pairs ignore_number_pairs '
           'ambiguous_without_number same_month_matches groups_after_same_month cross_month_matches')
    fields(d['august'], 'key_matches full_field_matches later_rows later_cents reused_numbers '
           'naive_cents overcount_cents')
    require(d['archive']==ARCHIVE and len(d['reports'])==4,'archive')
    for info,(name,digest),window in zip(d['reports'],FILES,WINDOWS):
        fields({k:v for k,v in info.items() if k not in ('url','sha256','start','end')},
               'bytes pages rows net_cents regular_positive drafts regular_negative negative_cents '
               'marked_zero summary_void_count summary_void_cents')
        require(info['url']==BASE+name and info['sha256']==digest and
                [info['start'],info['end']]==[dt.isoformat() for dt in window],'source')
        require(info['negative_cents']<0 and info['regular_negative']>0 and info['marked_zero']>=0,
                'void sign')
        require(info['regular_negative']+info['marked_zero']==info['summary_void_count'] and
                info['summary_void_cents']==info['negative_cents'] and
                info['rows']==info['regular_positive']+info['drafts']+info['summary_void_count'],'voids')
    j,k,short,long = d['reports']
    start = date.fromisoformat(j['start'])
    stop = date(2024,9,1)
    covered = sum((date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days+1
                  for r in (j,k,long))
    require(d['calendar_days']==(stop-start).days and d['covered_days']==covered and
            d['entry_days']==20<=covered, 'coverage or recorded entry days')
    aug = d['august']
    require(aug['key_matches']==aug['full_field_matches']==short['rows']==long['rows']-aug['later_rows']
            and aug['naive_cents']==long['net_cents']+short['net_cents']
            and aug['overcount_cents']==short['net_cents']==long['net_cents']-aug['later_cents'],'overlap')
    s = d['sample']
    for field in ('net_cents','regular_positive','rows'):
        require(s[field]==sum(r[field] for r in (j,k,long)),'sample')
    require(s['negative']==s['matched']+s['unmatched']==sum(r['regular_negative'] for r in (j,k,long)),
            'negative count')
    c = d['controls']
    # The grouped receipt alone cannot derive dates of individual matches.
    # Pin the replayed split and require the two windows to reconcile.
    require(c['same_month_matches']+c['cross_month_matches']==s['matched'] and
            (c['same_month_matches'],c['cross_month_matches'])==(3,5) and
            c['groups_after_same_month']==s['before_groups']==27 and
            s['after_groups']==25 and 0<=s['june_to_august']<=c['cross_month_matches'],
            'matching windows')
    require(s['before_groups']-s['after_groups']==s['eliminated_groups']==s['one_left'] and
            s['eliminated_checks']==s['offset_count']+s['one_left'] and
            s['before_checks']-s['after_checks']==s['eliminated_checks'] and
            0<s['offset_count']<=s['matched'],'repeat reconciliation')
    return d


def fetch(name):
    # No local cache or output of PDF contents. Reject redirects, large or changed sources.
    response = subprocess.run(['curl','-qfsS','--max-time','25','--max-filesize','3000000',BASE+name],
                              capture_output=True)
    require(response.returncode==0,'download failed')
    return response.stdout


def main(args):
    require(args in ([],['--live'],['--acquire']),'use --live, --acquire or no options')
    if args:
        fresh = validate(analyze([fetch(name) for name,_ in FILES]))
        if args==['--acquire']:
            print(json.dumps(fresh,indent=2))
            return
    saved = validate(json.loads(RECEIPT.read_text()))
    if args:
        require(saved==fresh,'receipt mismatch')
        print('Both PDF readers and all aggregate results agree.')
    else:
        print('Aggregate arithmetic verified. Use --live to reproduce from source bytes.')


if __name__=='__main__':
    try:
        main(sys.argv[1:])
    except Exception:
        raise SystemExit('Surfside verification failed. Check dependencies, source bytes and receipt. Raw diagnostics withheld.')

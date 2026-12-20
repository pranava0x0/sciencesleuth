"""Rebuild verified second-pass findings from local source snapshots."""
import json,re,datetime,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw';OUT=ROOT/'docs'
def read(n):
 p=ROOT/'data/evidence'/n.replace('met/','met-')
 return (p if p.exists() else RAW/n).read_text()
def load(n):return json.loads(read(n))
met=load('met/834275.json')
assert 'nemes tail' in met['title'] and 'beard (b)' in met['dimensions']
cr=load('crossref-000443123.json')['message'];err=load('crossref-000000297.json')['message']
assert any(x['type']=='retraction' for x in cr['updated-by'])
assert not any(x.get('DOI')=='10.33594/000000297' for x in cr['updated-by'])
assert cr['updated-by'][0].get('source')=='retraction-watch' and cr['updated-by'][0].get('record-id')=='24073'
assert err['type']=='journal-article' and err['title'][0].startswith('Erratum for') and err['issued']['date-parts'][0]==[2020,10,29]
ks=load('kepler-detail.json');poor=[x for x in ks if x['koi_max_mult_ev']<10]
x=next(x for x in ks if x['kepoi_name']=='K07833.01');r=read('K07833.01-pdf.txt')
assert '3.58' in r and '4.14' in r and '1.00 [6/6]' in r
pattern=r'(?m)^[ \t_“\"]*(?:On )?(\d{1,2}) (May|June|July|August|September|October|November)(?=[_., \t])[^\n]*'
text=read('dracula.txt');entries=[]
for m in re.finditer(pattern,text):
 d=datetime.datetime.strptime(m.group(1)+' '+m.group(2)+' 1897','%d %B %Y')
 entries.append({'date':d.strftime('%m-%d'),'day':d.timetuple().tm_yday,'heading':m.group(0).strip(),'offset':m.start()})
jumps=[{'from':a['date'],'to':b['date'],'days':a['day']-b['day']} for a,b in zip(entries,entries[1:]) if b['day']<a['day']]
jumps.sort(key=lambda x:-x['days']);assert jumps[0]['days']==57
# Values below are transcribed from the displayed primary report, not rounded ratios.
report_url='https://exoplanetarchive.ipac.caltech.edu/data/KeplerData/'+x['koi_datalink_dvs']
findings=[
{'id':'integrity','title':'A reinstated paper still has only a retraction link','summary':'Readers checking citation metadata may see a retraction without the later reinstatement. The journal restored this paper in 2020, but Crossref’s record links only to the retraction; the correction has a separate, unlinked record.',
'image':'assets/reinstatement-excerpt.png','alt':'Publisher statement that the paper’s results and conclusions continue to be valid','caption':'Publisher erratum, cropped excerpt · 10.33594/000000297',
'visual':'status','detail':'We joined Retraction Watch records by valid DOI, excluding placeholders such as “unavailable”, then fetched the original paper and both notices from Crossref. DOI 10.1159/000443123 has one updated-by item: retraction DOI 10.33594/000000268. Crossref marks that link as supplied by Retraction Watch (record 24073), not by the publisher. The reinstatement DOI 10.33594/000000297 is registered as a journal article titled “Erratum for Cell Physiol Biochem. 2016;38(5):1851-9”, and its update-to field is absent. Retraction Watch dates the reinstatement 1 September 2020; Crossref gives the notice a publication date of 29 October 2020. This demonstrates missing linkage in these responses, not that every database gets the status wrong. The notice and reinstatement are known; this cross-source linkage audit is the new result here.',
'sources':[['Publisher correction','https://www.cellphysiolbiochem.com/Articles/000297/PDF/000297.pdf'],['Original DOI metadata','https://api.crossref.org/works/10.1159/000443123'],['Correction metadata','https://api.crossref.org/works/10.33594/000000297'],['Retraction Watch data','https://gitlab.com/crossref/retraction-watch-data']],
'rows':[{'Record':'Original article','Linkage':'Retraction only'},{'Record':'Publisher correction','Linkage':'Restores validity'},{'Record':'Correction DOI','Linkage':'No update-to field'}]},
{'id':'amarna','title':'A museum fragment was reidentified, but one label was not updated','summary':'The Met changed an Egyptian statue fragment’s identification from a beard to part of a headdress. Its dimension label still says “beard.” This is a catalog correction to pursue, not a newly discovered artifact.',
'image':met['additionalImages'][1],'alt':'Limestone nemes-tail fragment, formerly described as a beard','caption':'The Met · 2019.344b · public domain',
'detail':'Object 834275 bundles a wig and a second fragment. The title and objectName use nemes tail, while the dimensions retain beard (b). Matching the suffix b matters: the apparent discrepancy is not a reference to the separate wig. The museum’s prose explicitly explains the reidentification and says no physical join to its other fragments is known. Dimensions remain 6.9 × 4.1 × 4.5 cm. The existing title history became visible by comparing fields rather than searching the current title alone.',
'sources':[['Met object page',met['objectURL']],['Met API','https://collectionapi.metmuseum.org/public/collection/v1/objects/834275']],
'rows':[{'Field':'Title','Description':'Wig (a) and nemes tail (b)'},{'Field':'Dimensions','Description':'beard (b): L. 6.9 × W. 4.1 × D. 4.5 cm'}]},
{'id':'kepler','title':'Is K07833.01 a planet or a binary star?','summary':'This star dims every 172.82 days. Alternating transits have similar depths, and no eclipse appears halfway between them. The pixels locate the dimming near the star. A planet and an unresolved binary are still possible.',
'image':'assets/kepler-folded.png','alt':'Measured Kepler flux folded at the known period, with depths for seven usable events','caption':'Our analysis of MAST light curves and target pixels · KIC 7300182',
'caseUrl':'kepler.html','caseLabel':'Light curves & pixels →',
'detail':'Downloaded 17 light curves and 17 target-pixel files. Seven of eight predicted events have usable local baselines; Q5 runs into a gap. A cubic baseline gives 276 ppm in PDCSAP and 275 ppm in SAP. Five baseline choices retain 276–357 ppm dips and put the source 0.25–0.44 arcseconds from the reference star. The 0.40-arcsecond joint result has statistical coordinate uncertainties of 0.15 and 0.17 arcseconds, plus unmodeled calibration errors. This is a new analysis of the measurements, not a new planet discovery. An unresolved eclipsing system remains possible.',
'sources':[['Full light-curve and pixel investigation','kepler.html'],['Measurements and file hashes','data/kepler-analysis.json'],['MAST target pixels','https://archive.stsci.edu/pub/kepler/target_pixel_files/0073/007300182/'],['Original NASA report',report_url]],
'rows':[{'Measurement':'Dip depth','Result':'276 ± 27 ppm (white-noise error)'},{'Measurement':'Joint source offset','Result':'0.33″ west, 0.22″ north'},{'Measurement':'Nearest separate Gaia source','Result':'8.4″ away'},{'Measurement':'Leave-one-event-out depths','Result':'262–289 ppm'}]},
{'id':'dracula','title':'Dracula’s largest date jump goes back 57 days','summary':'The novel moves from Mina’s August 1 entry to Seward’s June 5 account of Renfield. That is the largest backward jump among 173 explicitly dated passages we checked. A second edition confirms the sequence; this measures narrative structure, not a newly found manuscript.',
'image':'assets/dracula-page.png','alt':'Dracula page showing the transition to Seward’s June entries','caption':'Dracula · Toronto Metropolitan University edition · PDF p. 87',
'visual':'chronology','detail':'The script counts paragraph openings containing an explicit day and month, including the ship log’s “On …” entries. It excludes undated “Later” entries, dates mentioned inside prose, and non-date-led headings. Days are converted with one non-leap calendar solely to measure intervals; the novel’s year is not inferred. The largest three rewinds are Aug 1 → Jun 5 (57 days), Jun 30 → May 9 (52), and Aug 9 → Jul 6 (34). The independently typeset PDF places Aug 1 on PDF p.83 and Jun 5 on p.87. The numeric comparison is our corpus result; out-of-order narration is already a known feature of the novel.',
'sources':[['Gutenberg full text','https://www.gutenberg.org/ebooks/345'],['Second edition PDF','https://pressbooks.library.torontomu.ca/dracula/open/download?type=pdf']],
'rows':[{'From':j['from'],'Back to':j['to'],'Days':j['days']} for j in jumps],'timeline':entries},
{'id':'holmes','title':'A Sherlock Holmes explainer conflates two news stories','summary':'An explainer dates a Rochester story about signaling Mars to 1908, but its source gives 1909. The separate 1908 item concerns a London courtroom. This is a source correction, not a new historical event.',
'image':'https://quoteinvestigator.com/wp-content/uploads/2016/07/holmes09.jpg','alt':'Sidney Paget illustration of Holmes and Watson from Silver Blaze','caption':'Sidney Paget · The Strand, 1892 · public domain, via Quote Investigator',
'detail':'We followed BookBrowse’s stated citation and compared the topic, place and year. Quote Investigator separates the London courtroom anecdote (27 February 1908) from the Mars-signaling piece (Richmond Times Dispatch, 24 August 1909, p.6 col.7, acknowledging Rochester Post-Express). Fred Shapiro independently reports the Richmond date. This verifies a mismatch between the explainer and its cited source. The underlying newspaper scan was blocked by LOC (403), so we do not claim a fresh scan verification or a new earliest occurrence. The original one-book absence test did not settle provenance.',
'sources':[['BookBrowse claim','https://www.bookbrowse.com/expressions/detail/index.cfm/expression_number/337/elementary-my-dear-watson'],['Its cited source','https://quoteinvestigator.com/2016/07/14/watson/'],['Fred Shapiro’s research','https://www.yalealumnimagazine.com/articles/3670-you-can-quote-them-elementary-my-dear-reader']],
'rows':[{'Source':'BookBrowse','Year':1908,'Story':'Rochester / Mars mirrors'},{'Source':'Quote Investigator','Year':1908,'Story':'London / courtroom'},{'Source':'Quote Investigator','Year':1909,'Story':'Richmond via Rochester / Mars mirrors'}]}
]
for f in findings:f['category']={'amarna':'Archaeology','integrity':'Research integrity','kepler':'Astronomy','dracula':'Literary history','holmes':'Popular culture'}[f['id']]
findings.sort(key=lambda f:['amarna','integrity','kepler','dracula','holmes'].index(f['id']))
(OUT/'findings.json').write_text(json.dumps({'date':'2026-12-18','findings':findings},ensure_ascii=False,indent=2)+'\n')
# Derived observations retained separately for exact replication.
(OUT/'audit.json').write_text(json.dumps({'date_entries':entries,'backward_jumps':jumps,'low_mes':[x['kepoi_name'] for x in poor],'crossref_updated_by':cr['updated-by'],'correction_update_to':err.get('update-to'),'met_title':met['title'],'met_dimensions':met['dimensions']},ensure_ascii=False,indent=2)+'\n')
print(f'{len(findings)} findings; {len(entries)} date-led passages; {len(jumps)} rewinds; {len(poor)} low-MES candidates')

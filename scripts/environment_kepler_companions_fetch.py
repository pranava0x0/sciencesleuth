"""Verified-TLS primary catalog acquisition for the frozen companion screen."""
import json,hashlib,subprocess,urllib.parse,re,datetime
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'rawdata/raw/new/tess-k07833';records=[]
def fetch(name,url,args=None):
 p=RAW/name
 if not p.exists():subprocess.run(['curl','-fLsS','--max-time','60',url,'-o',str(p)]+(args or []),check=True)
 records.append(dict(file=name,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 return p
def tap(name,query,base='https://gea.esac.esa.int/tap-server/tap/sync'):
 return fetch(name,base+'?'+urllib.parse.urlencode(dict(REQUEST='doQuery',LANG='ADQL',QUERY=query,FORMAT='json')))
for table in ['gaia_source','nss_two_body_orbit','nss_acceleration_astro','nss_non_linear_spectro','nss_vim_fl','astrophysical_parameters']:
 try:tap('gaia-'+table+'.json','select * from gaiadr3.'+table+' where source_id=2077210462561453952')
 except subprocess.CalledProcessError as e:print('BLOCKED',table,e.returncode,flush=True)
# The official EB search requires a CSRF cookie and exact fields exposed by its form.
cookie=RAW/'eb-session.cookies'
page=fetch('eb-search-session.html','https://keplerebs.villanova.edu/search',['-c',str(cookie)])
class Form(HTMLParser):
 def __init__(self):super().__init__();self.fields={}
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='input' and a.get('name') and (a.get('type') in ['text','hidden','file'] or 'checked' in a):self.fields[a['name']]=a.get('value','on' if a.get('type')=='checkbox' else '')
form=Form();form.feed(page.read_text());fields=form.fields
fields.update(perpage='all',format='csv')
for col in ['ra','dec','pwidth','swidth','sep','pdepth','sdepth','incat']:fields['col_'+col]='on'
args=['-b',str(cookie),'-e','https://keplerebs.villanova.edu/search']
for k,v in fields.items():args+=['-F',k+'='+v]
try:fetch('eb-all.csv','https://keplerebs.villanova.edu/process_search',args)
except subprocess.CalledProcessError as e:print('BLOCKED EB',e.returncode)
tap('koi-all.json','select kepid,kepoi_name,koi_disposition,koi_period,koi_time0bk,koi_duration,ra,dec,koi_kepmag from cumulative','https://exoplanetarchive.ipac.caltech.edu/TAP/sync')
for name,catalog in [('lamost-frasca2022-cone.tsv','J/A+A/664/A78'),('lamost-frasca2016-cone.tsv','J/A+A/594/A39'),('lamost-qin2025.tsv','J/ApJS/280/19'),('apogee-dr17.tsv','III/286'),('lamost-dr5.tsv','V/164')]:
 params={'-source':catalog,'-c':'296.785543 42.880287','-c.rs':'5','-out.all':'','-out.max':'1000'}
 fetch(name,'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?'+urllib.parse.urlencode(params))
(RAW/'companion-manifest.json').write_text(json.dumps(dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=records,note='curl uses default certificate verification; no insecure TLS option. EB fields follow observed official search form.'),indent=2)+'\n')
print('Saved',len(records),'sources')

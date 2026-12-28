"""Frozen angular/period/epoch contamination screen using full primary catalogs."""
import csv,json,math
from pathlib import Path
from astropy.coordinates import SkyCoord
import astropy.units as u
from environment_kbonus_depth import P,E,D,RAW
TARGET=SkyCoord(296.785543*u.deg,42.880287*u.deg)
def distance(ra,dec):return TARGET.separation(SkyCoord(float(ra)*u.deg,float(dec)*u.deg)).arcmin
koi=json.loads((RAW/'koi-all.json').read_text())
lines=(RAW/'eb-all.csv').read_text().splitlines();i=next(i for i,s in enumerate(lines) if s.startswith('#InCat,'));eb=list(csv.DictReader([lines[i].lstrip('#')]+lines[i+1:]))
results=[]
for label,rows in [('KOI',koi),('EB',eb)]:
 near=[];period_matches=[];missing=0
 for r in rows:
  if label=='KOI':ident=str(r['kepid']);name=r['kepoi_name'];p=r['koi_period'];epoch=r['koi_time0bk'];ra=r['ra'];dec=r['dec'];duration=None if r['koi_duration'] is None else r['koi_duration']/24;second=None
  else:ident=r['KIC'];name='KIC '+ident;p=float(r['period']);epoch=float(r['bjd0'])-54833;ra=float(r['RA']);dec=float(r['DEC']);duration=float(r['pwidth'])*p;second=float(r['sep'])
  if ident=='7300182':continue
  if p is None or p<=0:continue
  sep=None if ra is None or dec is None or float(ra)<0 else float(distance(ra,dec))
  if sep is None:missing+=1
  record=dict(id=ident,name=name,period_days=p,epoch_bkjd=epoch,duration_days=duration,separation_arcmin=sep)
  if sep is not None and sep<=60:near.append(record)
  for ratio in [.5,1,2]:
   delta=p/ratio-P;drift=abs(delta)*1470/P
   if drift>D:continue
   z=dict(record,source_to_target_period_ratio=ratio,equivalent_period_difference_days=delta,mission_phase_drift_days=drift,primary_radius=sep is not None and sep<=2,extended_radius=sep is not None and sep<=60)
   if epoch is not None:
    centers=[E+n*P for n in range(8)];tolerance=max(D/2,duration/2 if duration is not None and duration>0 else D/2)+1765.464/86400
    phases=[0,.5] if label=='EB' else [0]
    # Also report actual catalog secondary phase for eccentric EBs, without replacing the frozen half-phase rule.
    phase_dist=lambda t,ph:abs((t-epoch-ph*p+p/2)%p-p/2)
    residuals=[min(phase_dist(t,ph) for ph in phases) for t in centers]
    z.update(timing_tolerance_days=tolerance,event_time_distances_days=residuals,overlap_count=sum(x<=tolerance for x in residuals),catalog_secondary_phase=second)
   period_matches.append(z)
 results.append(dict(catalog=label,rows=len(rows),unknown_positions=missing,within_2arcmin=[x for x in near if x['separation_arcmin']<=2],within_1degree=sorted(near,key=lambda x:x['separation_arcmin']),all_sky_period_matches=period_matches))
out=dict(target='K07833.01',target_period_days=P,target_epoch_bkjd=E,target_duration_days=D,equivalent_period_tolerance_days=D*P/1470,catalogs=results,
         conclusion='No match is a catalog-limited result, not exclusion of uncataloged, unresolved, or remote detector contamination.')
(RAW/'ephemeris-result.json').write_text(json.dumps(out,indent=2)+'\n')
for r in results:print(json.dumps(dict(catalog=r['catalog'],rows=r['rows'],nearby_2arcmin=r['within_2arcmin'],nearby_1degree_count=len(r['within_1degree']),period_matches=r['all_sky_period_matches']),indent=2))

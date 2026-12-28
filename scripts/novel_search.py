"""Bounded discovery search. All hits are unvetted leads, never confirmed planets or misuse.

Original public responses and FITS files are saved before parsing. Run 'planet'
or 'spending'. Search outcomes are not used to redefine the input selection.
"""
from pathlib import Path
import os,csv,io,concurrent.futures, datetime as dt, hashlib, json, math, re, sys, urllib.parse, urllib.request
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'data/raw/new/novel-search'/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
BASE.mkdir(parents=True,exist_ok=True)
MANIFEST=[]
def save(name,url,payload=None):
    p=BASE/name;p.parent.mkdir(parents=True,exist_ok=True)
    body=None if payload is None else urllib.parse.urlencode({'request':json.dumps(payload)}).encode()
    identity=dict(url=url,request=payload)
    metadata=p.with_suffix(p.suffix+'.source.json')
    if p.exists():
        if not metadata.exists() or any(json.loads(metadata.read_text()).get(k)!=v for k,v in identity.items()):
            raise ValueError('Cached response request does not match: '+name)
    if not p.exists():
        req=urllib.request.Request(url,data=body,headers={'User-Agent':'Mozilla/5.0 ScienceSleuth research','Content-Type':'application/x-www-form-urlencoded'})
        with urllib.request.urlopen(req,timeout=120) as response:
            p.with_suffix(p.suffix+'.part').write_bytes(response.read())
        p.with_suffix(p.suffix+'.part').replace(p)
        metadata.write_text(json.dumps(dict(**identity,captured_utc=dt.datetime.now(dt.timezone.utc).isoformat()),indent=2)+'\n')
    MANIFEST.append(dict(file=name,url=url,request=payload,captured_utc=json.loads(metadata.read_text())['captured_utc'],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size))
    (BASE/'manifest.json').write_text(json.dumps(MANIFEST,indent=2)+'\n')
    return p
def emit(name,value):
    (BASE/name).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
    print('SEARCH_RESULT '+name+' '+json.dumps(value,separators=(',',':'),allow_nan=False),flush=True)
def mast(name,service,params):
    req=dict(service=service,params=params,format='json',pagesize=10000,page=1)
    result=json.loads(save(name,'https://mast.stsci.edu/api/v0/invoke',req).read_text())
    if result.get('status')=='ERROR':raise RuntimeError(result)
    return result
def tap(name,query):
    return json.loads(save(name,'https://exoplanetarchive.ipac.caltech.edu/TAP/sync?'+urllib.parse.urlencode(dict(query=query,format='json'))).read_text())
def canonical_tic(value):
    value=str(value or '').strip().upper().removeprefix('TIC').strip()
    if value.endswith('.0'):value=value[:-2]
    return str(int(value)) if value.isdigit() else None
def write_community_ids(path,community,idkey):
    """Star IDs only: the full community table also names its submitters."""
    ids=sorted({canonical_tic(x[idkey]) for x in community}-{None},key=int)
    path.write_text(json.dumps(dict(source='community.csv; original SHA-256 is in manifest.json',rows=len(community),tic=ids))+'\n')
def prior_targets():
    """Never spend another discovery slot on a target inspected in a frozen run."""
    seen=set()
    for path in (ROOT/'data/research').glob('planet-search-*.json'):
        obj=json.loads(path.read_text())
        for key in ('ranked','excluded','errors'):
            for row in obj.get(key,[]):
                tid=canonical_tic(row.get('tic'))
                if tid:seen.add(tid)
    return seen

def variability_reasons(row,wide,inverted_snr):
    """Conservative triage, not a calibrated planet classifier or false-alarm test."""
    reasons=[]
    if wide['duration_hours']>=8:reasons.append('wide fit reaches 8–10 hours')
    if wide['duration_hours']/24/wide['period_days']>.1:reasons.append('wide fit duty cycle exceeds 10 percent')
    if abs(wide['period_days']/row['period_days']-1)>.03:reasons.append('period changes over 3 percent with wider duration grid')
    if wide['harmonic_delta_log_likelihood']>=0:reasons.append('smooth harmonic preferred in wider fit')
    if inverted_snr>=.8*wide['formal_snr']:reasons.append('upward-pulse search at least 80 percent as strong')
    return reasons

def planet():
    import numpy as np
    from astropy.io import fits
    from astropy.timeseries import BoxLeastSquares
    from scipy.ndimage import median_filter
    # MAST's public AWS mirror avoids the timed-out CAOM inventory services.
    # Inspect the latest sector, in lexicographic TIC order, before seeing transit scores.
    import xml.etree.ElementTree as ET
    ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
    url='https://stpubdata.s3.amazonaws.com/?'+urllib.parse.urlencode(
        {'list-type':2,'prefix':'tess/public/tid/','delimiter':'/','max-keys':1000})
    root=ET.fromstring(save('sector-list.xml',url).read_bytes())
    assert root.findtext('s:IsTruncated',namespaces=ns)=='false','Truncated sector inventory'
    prefixes=[e.text for e in root.findall('s:CommonPrefixes/s:Prefix',ns) if re.search(r'/s[0-9]{4}/$',e.text)]
    assert prefixes,'No TESS sector prefixes'
    # DRN 145 lists normal science sector 107. Sector 1751 is a short comet visit.
    sector=int(os.environ.get('TESS_SECTOR','107'));prefix='tess/public/tid/s%04d/'%sector
    assert prefix in prefixes, 'Published sector absent from mirror'
    rows=[];token=None
    for page in range(12):
        params={'list-type':2,'prefix':prefix,'max-keys':1000}
        if token:params['continuation-token']=token
        root=ET.fromstring(save('sector-files-%03d.xml'%page,'https://stpubdata.s3.amazonaws.com/?'+urllib.parse.urlencode(params)).read_bytes())
        for e in root.findall('s:Contents/s:Key',ns):
            if not e.text.endswith('_lc.fits'):continue
            match=re.search(r'-s[0-9]{4}-([0-9]{16})-',e.text)
            if match:rows.append(dict(target_name=str(int(match[1])),t_min=sector,dataURL='https://stpubdata.s3.amazonaws.com/'+e.text))
        if root.findtext('s:IsTruncated',namespaces=ns)=='false':break
        next_token=root.findtext('s:NextContinuationToken',namespaces=ns)
        if not next_token or next_token==token:raise ValueError('S3 pagination failed')
        token=next_token
    assert rows,'No light curves in bounded inventory'
    obs=dict(data=rows)
    tois=tap('toi.json','select tid,toi,pl_orbper from toi')
    confirmed=tap('confirmed.json','select distinct tic_id,pl_name,pl_orbper from pscomppars')
    assert len(tois)>1000 and len(confirmed)>1000, 'Catalog response unexpectedly incomplete'
    excluded={canonical_tic(x.get('tid')) for x in tois}
    excluded.update(canonical_tic(x.get('tic_id')) for x in confirmed)
    community=list(csv.DictReader(io.StringIO(save('community.csv','https://exofop.ipac.caltech.edu/tess/json/ctois.csv').read_text())))
    if len(community)<100:raise ValueError('Incomplete community candidate table')
    idkey=next((k for k in community[0] if k.lower().replace(' ','') in ['ticid','tic','tid']),None)
    if not idkey:raise ValueError('Unknown community candidate schema: '+str(list(community[0])))
    excluded.update(canonical_tic(x[idkey]) for x in community)
    write_community_ids(BASE/'community-ids.json',community,idkey)
    excluded.discard(None)
    previously_inspected=prior_targets()
    excluded.update(previously_inspected)
    for r in obs['data']:r['target_name']=canonical_tic(r.get('target_name'))
    usable=[r for r in obs.get('data',[]) if str(r.get('target_name','')).isdigit() and r.get('dataURL') and str(r['target_name']) not in excluded and int(r['target_name'])%2==sector%2]
    latest={}
    for r in sorted(usable,key=lambda x:float(x.get('t_min') or 0),reverse=True):
        latest.setdefault(str(r['target_name']),r)
    pool=sorted(latest.values(),key=lambda x:(-float(x.get('t_min') or 0),str(x['target_name'])))
    results=[];rejected=[];errors=[]
    for r in pool[:1500]:
        tid=str(r['target_name']);uri=r['dataURL'];url=uri if uri.startswith('https://') else 'https://mast.stsci.edu/api/v0.1/Download/file?'+urllib.parse.urlencode(dict(uri=uri))
        try:
            p=save('tess/'+tid+'-'+uri.split('/')[-1],url)
            with fits.open(p) as h:
                head=h[0].header;d=h[1].data
                radius=float(head.get('RADIUS') or 'nan');temp=float(head.get('TEFF') or 'nan');mag=float(head.get('TESSMAG') or 'nan')
                if not(.4<=radius<=1.6 and 3500<=temp<=7000 and 7<=mag<=13.5):
                    rejected.append(dict(tic=tid,reason='outside fixed stellar radius, temperature or magnitude bounds'));continue
                names=d.names
                if not all(k in names for k in ['TIME','PDCSAP_FLUX','PDCSAP_FLUX_ERR','QUALITY']):
                    raise ValueError('No SPOC light curve columns')
                good=(d['QUALITY']==0)&np.isfinite(d['TIME'])&np.isfinite(d['PDCSAP_FLUX'])&(d['PDCSAP_FLUX']>0)&(d['PDCSAP_FLUX_ERR']>0)
                t=np.array(d['TIME'][good],float);f=np.array(d['PDCSAP_FLUX'][good],float);err=np.array(d['PDCSAP_FLUX_ERR'][good],float)
                sector=int(head['SECTOR']);ra=float(head['RA_OBJ']);dec=float(head['DEC_OBJ'])
            if len(t)<1000 or np.ptp(t)<15:rejected.append(dict(tic=tid,reason='insufficient time coverage'));continue
            idx=np.argsort(t);t,f,err=t[idx],f[idx],err[idx];segments=np.split(np.arange(len(t)),np.flatnonzero(np.diff(t)>.5)+1)
            keep=[];flux=[];unc=[]
            for ids in segments:
                if len(ids)<100 or np.ptp(t[ids])<2:continue
                cadence=float(np.median(np.diff(t[ids])));width=max(3,int(1/cadence)//2*2+1)
                trend=median_filter(f[ids],size=width,mode='nearest')
                inner=(t[ids]>t[ids[0]]+.5)&(t[ids]<t[ids[-1]]-.5)
                keep.extend(t[ids][inner]);flux.extend((f[ids]/trend)[inner]);unc.extend((err[ids]/trend)[inner])
            t=np.array(keep);f=np.array(flux);err=np.array(unc)
            # Twenty-minute weighted bins; gaps remain gaps.
            bins=np.floor((t-t.min())*72).astype(int);bt=[];bf=[];be=[]
            for b in np.unique(bins):
                m=bins==b;w=1/err[m]**2
                bt.append(float(np.average(t[m],weights=w)));bf.append(float(np.average(f[m],weights=w)));be.append(float(1/np.sqrt(w.sum())))
            t,f,err=map(np.asarray,[bt,bf,be])
            robust=1.4826*np.median(np.abs(np.diff(f)-np.median(np.diff(f))))/np.sqrt(2)
            err=np.maximum(err,robust)
            model=BoxLeastSquares(t,f,err)
            periods=1/np.linspace(1/13,1/.7,12000)[::-1]
            durations=np.array([1,2,3,4])/24
            power=model.power(periods,durations,objective='snr',oversample=5)
            j=int(np.argmax(power.power));period=float(power.period[j]);duration=float(power.duration[j]);epoch=float(power.transit_time[j])
            stats=model.compute_stats(period,duration,epoch)
            valid_events=int(np.sum(np.array(stats['per_transit_count'])>=3))
            row=dict(tic=tid,sector=sector,ra=ra,dec=dec,radius_solar=radius,teff=temp,tess_mag=mag,
                period_days=period,duration_hours=duration*24,epoch_btjd=epoch,depth_ppm=float(power.depth[j]*1e6),
                formal_snr=float(power.depth_snr[j]),observed_transits=valid_events,
                odd_depth_ppm=float(stats['depth_odd'][0]*1e6),even_depth_ppm=float(stats['depth_even'][0]*1e6),
                odd_even_sigma=float(abs(stats['depth_odd'][0]-stats['depth_even'][0])/math.hypot(stats['depth_odd'][1],stats['depth_even'][1])),
                secondary_depth_ppm=float(stats['depth_phased'][0]*1e6),secondary_sigma=float(stats['depth_phased'][0]/stats['depth_phased'][1]),harmonic_delta_log_likelihood=float(stats['harmonic_delta_log_likelihood']),
                approximate_radius_earth=float(radius*np.sqrt(max(power.depth[j],0))*109.1),
                source=url,input_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),file=str(p.relative_to(BASE)))
            if not all(math.isfinite(v) for v in row.values() if isinstance(v,float)):raise ValueError('nonfinite statistic')
            results.append(row)
            np.savez_compressed(BASE/'tess'/(tid+'-processed.npz'),time=t,flux=f,error=err)
            emit('planet-progress.json',dict(searched=len(results),last=row))
            if len(results)>=250:break
        except Exception as e:
            errors.append(dict(tic=tid,error=str(e)));print('TARGET_ERROR',tid,type(e).__name__,str(e)[:180],flush=True)
    if not results:
        emit('planet-empty.json',dict(excluded=rejected,errors=errors))
        raise RuntimeError('No eligible light curves searched; no planet result')
    ranked=sorted(results,key=lambda x:x['formal_snr'],reverse=True)
    emit('planet-search.json',dict(selection=dict(inventory='Up to 12000 object keys in selected sector; lexicographic TIC selection, no sky completeness claim',sector=sector,previously_inspected_excluded=len(previously_inspected),partition='even TICs in even sector; odd TICs in odd sector',observations=len(obs.get('data',[])),uncatalogued_targets=len(pool),max_inspected=1500,max_searched=250),
        searched=len(results),ranked=ranked,excluded=rejected,errors=errors,
        caveat='An absence from TOI and confirmed-planet tables is only a catalog screen. Signals require literature, eclipsing-binary, instrumental, neighboring-source and repeat-sector checks. No new planet is established.'))
    if __name__=='__main__':sys.modules['novel_search']=sys.modules[__name__]
    import planet_vet
    shortlist=[r for r in ranked if r['formal_snr']>=8 and r['observed_transits']>=3 and r['odd_even_sigma']<3 and abs(r['secondary_sigma'])<3 and r['harmonic_delta_log_likelihood']<0]
    survivors=[];triage=[]
    # Inspect at most 12 initial hits; each uses the same full period grid for
    # positive and negative pulses. Broad/unstable signals receive no sector vet.
    for candidate in shortlist[:12]:
        d=np.load(BASE/'tess'/(candidate['tic']+'-processed.npz'))
        model=BoxLeastSquares(d['time'],d['flux'],d['error'])
        wide=model.power(periods,np.array([1,2,3,4,6,8,10])/24,objective='snr',oversample=5)
        j=int(np.argmax(wide.power))
        stats=model.compute_stats(wide.period[j],wide.duration[j],wide.transit_time[j])
        diagnostic=dict(period_days=float(wide.period[j]),duration_hours=float(wide.duration[j]*24),
            formal_snr=float(wide.depth_snr[j]),harmonic_delta_log_likelihood=float(stats['harmonic_delta_log_likelihood']))
        inv=BoxLeastSquares(d['time'],2-d['flux'],d['error']).power(
            periods,np.array([1,2,3,4,6,8,10])/24,objective='snr',oversample=5)
        inv_snr=float(np.max(inv.depth_snr))
        reasons=variability_reasons(candidate,diagnostic,inv_snr)
        triage.append(dict(tic=candidate['tic'],wide=diagnostic,inverted_snr=inv_snr,reasons=reasons))
        if not reasons:survivors.append(candidate)
    emit('variability-triage.json',dict(initial_shortlist=len(shortlist),checked=triage,
        uninspected_initial_hits=max(0,len(shortlist)-12),
        caveat='Conservative budget gate; real planets can be rejected. Not a calibrated false-alarm probability.'))
    emit('shortlist.json',survivors[:2])
    for candidate in survivors[:2]:
        try:planet_vet.run(candidate)
        except Exception as exc:emit('vet-error-'+candidate['tic']+'.json',dict(error=str(exc)))
from dc_dates import order_day
def check_inventory(before,after,rows):
    if set(before)!=set(after) or set(before)!={r['OBJECT_ID'] for r in rows}:
        raise ValueError('Order inventory changed or pages omitted object IDs')
def deduplicate(rows):
    from collections import defaultdict
    byroot=defaultdict(list)
    for r in rows:
        m=re.fullmatch(r'(.+?)(?:-V([0-9]+))?',r['PONUMBER'])
        byroot[m[1]].append((int(m[2] or 1),r))
    result={};conflicts=[]
    substantive=['POTOTAL','SUPPLIER','REQUISTIONNUMBER','STATUS','CONTRACTNUMBER','POTITLE','ORDEREDDATE','FISCALYEAR']
    for root,items in byroot.items():
        latest=max(v for v,r in items);group=[r for v,r in items if v==latest]
        agencies={str(r.get('AGENCY_ACRONYM') or '').strip() for r in group}-{''}
        disagree=len(agencies)>1 or any(len({str(r.get(k) or '').strip() for r in group})>1 for k in substantive)
        if disagree:conflicts.append(root);continue
        chosen=sorted(group,key=lambda r:(not bool(str(r.get('AGENCY_ACRONYM') or '').strip()),r['OBJECT_ID']))[0]
        result[root]=chosen
    return result,sorted(conflicts)
def spending():
    from collections import defaultdict
    base='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16/query?'
    where="FISCALYEAR IN ('2022','2023','2024','2025','2026')"
    fields='OBJECT_ID,PONUMBER,STATUS,CONTRACTNUMBER,SUPPLIER,POTOTAL,FISCALYEAR,AGENCY_ACRONYM,ORDEREDDATE,POTITLE,REQUISTIONNUMBER'
    def query(name,**kw):
        url=base+urllib.parse.urlencode(dict(f='json',where=where,returnGeometry='false',**kw))
        data=json.loads(save(name,url).read_text())
        if 'error' in data:raise RuntimeError(data['error'])
        return data
    inventory_before=query('dc-inventory-before.json',returnIdsOnly='true')['objectIds']
    expected=query('dc-count.json',returnCountOnly='true')['count'];rows=[]
    for offset in range(0,expected,1000):
        data=query('dc-orders-%06d.json'%offset,outFields=fields,orderByFields='OBJECT_ID ASC',resultOffset=offset,resultRecordCount=1000)
        rows.extend(x['attributes'] for x in data['features'])
    assert len(rows)==expected,(len(rows),expected)
    inventory_after=query('dc-inventory-after.json',returnIdsOnly='true')['objectIds']
    check_inventory(inventory_before,inventory_after,rows)
    unique,conflicts=deduplicate(rows)
    clean=[r for r in unique.values() if float(r.get('POTOTAL') or 0)>0 and not re.search('CANCEL',str(r.get('STATUS')),re.I)]
    blocked=set(conflicts)
    groups=defaultdict(list)
    for r in clean:
        req=str(r.get('REQUISTIONNUMBER') or '').strip()
        if req and req.upper() not in {'N/A','NONE','NULL','0'}:
            groups[(r.get('AGENCY_ACRONYM'),r.get('SUPPLIER'),req)].append(r)
    known=re.compile('ABC TECH|BAYNE|MDM OFFICE|SAMU|CITYSCHOOLS|LASER ART|VISION SECURITY|MIDTOWN|SOIL AND LAND|IEM INTERNATIONAL',re.I)
    findings=[]
    for key,rs in groups.items():
        if len(rs)<2 or known.search(str(key[1])):continue
        amounts=[float(r['POTOTAL']) for r in rs]
        for limit in [10000,100000,1000000]:
            if max(amounts)<=limit and sum(amounts)>limit and sum(a>=.9*limit for a in amounts)>=2:
                dates=[order_day(r['ORDEREDDATE']) for r in rs if r.get('ORDEREDDATE')]
                findings.append(dict(agency=key[0],supplier=key[1],requisition=key[2],orders=len(rs),total=round(sum(amounts),2),screen_amount=limit,
                    dates=sorted(set(dates)),rows=rs))
                break
    titlegroups=defaultdict(list)
    for r in clean:
        title=' '.join(str(r.get('POTITLE') or '').upper().split())
        if len(title)<15 or known.search(str(r.get('SUPPLIER'))):continue
        titlegroups[(r.get('AGENCY_ACRONYM'),r.get('SUPPLIER'),title)].append(r)
    related=[]
    for key,rs in titlegroups.items():
        ordered=sorted(rs,key=lambda r:r.get('ORDEREDDATE') or 0)
        clusters=[]
        for r in ordered:
            if not r.get('ORDEREDDATE'):continue
            if clusters and (dt.date.fromisoformat(order_day(r['ORDEREDDATE']))-dt.date.fromisoformat(order_day(clusters[-1][0]['ORDEREDDATE']))).days<=7:clusters[-1].append(r)
            else:clusters.append([r])
        for group in clusters:
            if len(group)<2:continue
            amounts=[float(r['POTOTAL']) for r in group]
            for limit in [10000,100000,1000000]:
                if max(amounts)<=limit and sum(amounts)>limit and sum(a>=.9*limit for a in amounts)>=2:
                    related.append(dict(agency=key[0],supplier=key[1],title=key[2],orders=len(group),
                        total=round(sum(amounts),2),screen_amount=limit,rows=group))
                    break
    related.sort(key=lambda x:(-x['orders'],-x['total']))
    findings.sort(key=lambda x:(-x['orders'],-x['total']))
    emit('spending-search.json',dict(source=base,where=where,source_rows=expected,distinct_pos=len(unique),conflicting_pos=sorted(blocked),
        kept_orders=len(clean),groups_screened=len(groups),matching_groups=len(findings),leads=findings[:20],same_title_seven_day_groups=related[:20],same_title_groups_found=len(related),
        caveat='A shared requisition is stronger linkage than matching amounts. It does not prove the spending route, same requirement, missing approval or improper payment. Excluded named examples already discussed on the site.'))
if __name__=='__main__':
    {'planet':planet,'spending':spending}[sys.argv[1]]()

"""Potomac source reconciliation and a bounded same-day monitoring comparison."""
import json,re,datetime,argparse
from pathlib import Path
import numpy as np
import pandas as pd
import fitz
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'rawdata/raw/new/environment/potomac2026'

def extract():
 doc=fitz.open(RAW/'ecoli-through-sept10.pdf');out=[];failures=[]
 for i,page in enumerate(doc):
  text=page.get_text();dates=list(re.finditer(r'\b(\d{1,2}/\d{1,2}/(?:2026|26))\b',text))
  cols=['upstream','swainson']+(['minnie_north','minnie_south'] if i>=2 else [])+(['sycamore','lock6'] if i>=4 else [])+(['fletcher','georgetown','anacostia','harbor'] if i<27 else [])
  for j,d in enumerate(dates):
   chunk=text[d.end():dates[j+1].start() if j+1<len(dates) else len(text)].strip()
   tokens=[re.sub(r'\s+',' ',t).strip() for t in re.findall(r'[<>]?\s*\d[\d,]*(?:\.\d+)?|N/S|\*?Not\s+sampled|N/A',chunk)]
   if len(tokens)!=len(cols):failures.append(dict(page=i+1,date=d.group(),tokens=tokens));continue
   date=datetime.datetime.strptime(d.group(),'%m/%d/%Y' if len(d.group().split('/')[-1])==4 else '%m/%d/%y').date().isoformat()
   for site,v in zip(cols,tokens):out.append(dict(date=date,site=site,raw_value=v,pdf_page=i+1))
 (RAW/'pdf-extracted.json').write_text(json.dumps(out,indent=2)+'\n')
 assert not failures,failures
 return pd.DataFrame(out)

def decode(v):
 s=str(v).strip().replace(',','')
 m=re.fullmatch(r'([<>]?)\s*(\d+(?:\.\d+)?)',s)
 return (m.group(1),float(m.group(2))) if m else ('missing',None)

def regional():
 d=pd.DataFrame([r['attributes'] for r in json.loads((RAW/'regional-samples.json').read_text())])
 d['date']=pd.to_datetime(d.CollectionDate,unit='ms',utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
 return d

def rain_coverage():
 out=[]
 for station in ['USW00013743','USW00093738']:
  d=pd.DataFrame(json.loads((RAW/(station+'.json')).read_text()));d['DATE']=pd.to_datetime(d.DATE);d=d.set_index('DATE');p=d.PRCP.astype(float);rain=p.rolling(3).sum().shift(1)
  assert not p.isna().any()
  for name,start,end in [('training','2026-03-15','2026-05-31'),('heldout','2026-06-01','2026-08-07')]:
   r=rain.loc[start:end];idx=np.flatnonzero(r>=10);clusters=[]
   for i in idx:
    if not clusters or i-clusters[-1][-1]>=4:clusters.append([int(i)])
    else:clusters[-1].append(int(i))
   out.append(dict(station=station,interval=name,wet_days=int((r>=10).sum()),dry_days=int((r<2.5).sum()),wet_clusters=len(clusters),clusters=[dict(start=str(r.index[c[0]].date()),end=str(r.index[c[-1]].date())) for c in clusters],passes_minimum=len(clusters)>=6))
 result=dict(status='Stopped before outcome comparison: insufficient independent wet clusters.',coverage=out)
 (RAW/'rain-coverage-result.json').write_text(json.dumps(result,indent=2)+'\n');return result

def pairs_and_qc():
 pdf=extract();d=regional();a=d[(d.Source=='DC Water')&(d.SiteName=="Fletcher's Boathouse")];b=d[(d.Source=='DOEE')&(d.SiteName=="Fletcher's Cove")]
 pairs=a.merge(b,on='date',suffixes=('_dcw','_doee'),validate='one_to_one');pairs=pairs[pairs.date.between('2026-02-10','2026-08-07')].sort_values('date');qc=[]
 for _,r in pairs.iterrows():
  pp=pdf[(pdf.site=='fletcher')&(pdf.date==r.date)];values=sorted(set(pp.raw_value));flag=str(r.ineq_sign_dcw or '').strip();v=r.result_plottable_dcw
  match=len(values)==1 and decode(values[0])==(flag,float(v))
  qc.append(dict(date=r.date,regional_value=v,regional_inequality=flag,pdf_values=values,pdf_pages=pp.pdf_page.tolist(),exact_match=bool(match)))
 (RAW/'fletcher-source-qc.json').write_text(json.dumps(qc,indent=2)+'\n')
 pairs.to_csv(RAW/'fletcher-paired-raw.csv',index=False)
 print(json.dumps(dict(pairs=len(pairs),exact_matches=sum(r['exact_match'] for r in qc),mismatches=[r for r in qc if not r['exact_match']],qualifiers_dcw=pairs.ineq_sign_dcw.fillna('').value_counts().to_dict(),qualifiers_doee=pairs.ineq_sign_doee.fillna('').value_counts().to_dict()),indent=2))
 return pairs,qc

def summary(frame,seed=20261220):
 x=frame['log_ratio'].to_numpy();calendar=pd.date_range(frame.index.min(),frame.index.max(),freq='D');full=frame['log_ratio'].reindex(calendar).to_numpy();rng=np.random.default_rng(seed)
 intervals={}
 for block in [7,3,14]:
  starts=rng.integers(0,max(1,len(full)-block+1),size=(10000,int(np.ceil(len(full)/block))))
  idx=(starts[:,:,None]+np.arange(block)[None,None,:]).reshape(10000,-1)[:,:len(full)]
  boots=np.nanmedian(full[np.minimum(idx,len(full)-1)],axis=1);intervals[str(block)]=[float(v) for v in np.nanquantile(boots,[.025,.975])]
 return dict(paired_days=len(frame),first_date=str(frame.index.min().date()),last_date=str(frame.index.max().date()),median_log10_ratio=float(np.median(x)),median_ratio=float(10**np.median(x)),empirical_ratio_percentiles_5_95=[float(10**v) for v in np.quantile(x,[.05,.95])],fraction_over_factor={str(f):float(np.mean(abs(x)>np.log10(f))) for f in [2,5,10]},bootstrap_log10_intervals_by_calendar_block=intervals,bootstrap_ratio_interval_7day=[float(10**v) for v in intervals['7']])

def analyze(pairs,qc):
 exact={r['date'] for r in qc if r['exact_match']};excluded=[];rows=[]
 for _,r in pairs.iterrows():
  reason=None
  if r.date not in exact:reason='Unresolved discrepancy between regional DC Water value and original PDF.'
  elif r.ineq_sign_dcw=='>' or r.ineq_sign_doee=='>':reason='Right-censored concentration has no finite upper bound.'
  elif not np.isfinite(r.result_plottable_dcw) or not np.isfinite(r.result_plottable_doee):reason='Missing concentration.'
  if reason:excluded.append(dict(date=r.date,reason=reason));continue
  dc=float(r.result_plottable_dcw);de=float(r.result_plottable_doee)
  if r.ineq_sign_dcw=='<':dc/=2
  if r.ineq_sign_doee=='<':de/=2
  rows.append(dict(date=r.date,dc_water=dc,doee_hosted=de,log_ratio=float(np.log10((dc+1)/(de+1))),dc_water_objectid=int(r.ObjectId_dcw),doee_hosted_objectid=int(r.ObjectId_doee)))
 frame=pd.DataFrame(rows);frame['date']=pd.to_datetime(frame.date);frame=frame.set_index('date').sort_index();mid=len(frame)//2
 assert min(mid,len(frame)-mid)>=20
 parts={'all':summary(frame),'early_half':summary(frame.iloc[:mid]),'late_half':summary(frame.iloc[mid:])}
 direction=[]
 for key in ['early_half','late_half']:
  r=parts[key];ci=r['bootstrap_ratio_interval_7day'];direction.append(1 if r['median_ratio']>2 and ci[0]>1 else -1 if r['median_ratio']<.5 and ci[1]<1 else 0)
 sensitivities=[]
 for pseudo in [.5,2]:
  copy=frame.copy();copy['log_ratio']=np.log10((copy.dc_water+pseudo)/(copy.doee_hosted+pseudo));sensitivities.append(dict(pseudocount=pseudo,median_ratio=float(10**copy.log_ratio.median())))
 result=dict(status='Descriptive same-day monitoring comparison; analytical equivalence and causal bias are not tested.',paired_before_exclusions=len(pairs),excluded=excluded,measurements=parts,replicated_large_directional_offset=bool(direction[0]!=0 and direction[0]==direction[1]),pseudocount_sensitivity=sensitivities,limitations=['Coordinates identify nearby named sites, not proven identical water parcels.','DC Water collection times are normalized; simultaneous sampling is unverified.','DOEE-hosted series was sampled by EPA March 16 through early May.','MPN sampling error, intraday river variability, assay methods and compilation error are not separated.','No safety or regulatory determination.'])
 (RAW/'paired-program-result.json').write_text(json.dumps(result,indent=2)+'\n');frame.to_csv(RAW/'fletcher-paired-eligible.csv')
 print(json.dumps(result,indent=2))
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,axs=plt.subplots(1,2,figsize=(11,4.5));a=axs[0];a.scatter(frame.doee_hosted+1,frame.dc_water+1,s=22,c='#286b8b',alpha=.75)
 lim=[min(frame.doee_hosted.min(),frame.dc_water.min())+1,max(frame.doee_hosted.max(),frame.dc_water.max())+1];z=np.geomspace(lim[0]/2,lim[1]*2,100)
 a.plot(z,z,color='black',lw=1,label='Equal');a.plot(z,z*2,'--',color='#a9a9a9',lw=1,label='Factor two');a.plot(z,z/2,'--',color='#a9a9a9',lw=1);a.set(xscale='log',yscale='log',xlim=lim,ylim=lim,xlabel='DOEE-hosted series + 1 (MPN/100 mL)',ylabel='DC Water + 1 (MPN/100 mL)',title='Paired calendar days at Fletcher’s');a.legend(fontsize=8)
 a=axs[1];a.plot(frame.index,frame.log_ratio,'o',color='#286b8b',ms=3);a.axhline(0,color='black',lw=1);a.axhline(np.log10(2),color='#a9a9a9',ls='--',lw=1);a.axhline(-np.log10(2),color='#a9a9a9',ls='--',lw=1);a.axvline(frame.index[mid],color='#be652b',ls=':',label='Prespecified halfway split');a.set(ylabel='log10[(DC Water + 1)/(DOEE-hosted + 1)]',title='Timing and methods are not matched');a.legend(fontsize=8);fig.autofmt_xdate();fig.suptitle(f"{len(frame)} source-reconciled same-day pairs; not simultaneous samples");fig.tight_layout();fig.savefig(RAW/'fletcher-paired-programs.png',dpi=180)
 return result

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--analyze',action='store_true');args=parser.parse_args()
 rain_coverage();pairs,qc=pairs_and_qc()
 if args.analyze:analyze(pairs,qc)

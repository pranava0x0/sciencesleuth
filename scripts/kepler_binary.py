"""Odd/even and secondary-eclipse tests at a fixed published ephemeris."""
import json
import numpy as np
from astropy.io import fits
from kepler_pixels import ROOT,RAW,PERIOD,EPOCH,DURATION
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
quarters=[]
for p in sorted(RAW.glob('*llc.fits')):
 with fits.open(p) as h:
  d=h[1].data;m=(d['SAP_QUALITY']==0)&np.isfinite(d['TIME'])&np.isfinite(d['PDCSAP_FLUX'])&(d['PDCSAP_FLUX_ERR']>0)
  quarters.append((h[0].header['QUARTER'],d['TIME'][m],d['PDCSAP_FLUX'][m],d['PDCSAP_FLUX_ERR'][m]))
def measure(center,duration=DURATION,window=1.,degree=3):
 for q,t,y,e in quarters:
  lo,hi=np.searchsorted(t,[center-window,center+window]);dt=t[lo:hi]-center;yy=y[lo:hi];ee=e[lo:hi];inside=abs(dt)<=duration/2
  if inside.sum()<max(4,int(duration/.020434*.55)) or (dt< -max(.25,duration)).sum()<8 or (dt>max(.25,duration)).sum()<8:continue
  x=np.column_stack([*(dt**k for k in range(degree+1)),-inside.astype(float)]);a=x/ee[:,None];iv=np.linalg.inv(a.T@a);b=iv@(a.T@(yy/ee));res=yy-x@b
  err=np.sqrt(iv[-1,-1]*max(1,np.sum((res/ee)**2)/(len(dt)-5)))
  return {'quarter':q,'depth':float(b[-1]/b[0]*1e6),'error':float(err/b[0]*1e6),'n':int(inside.sum())}
def combine(rows):
 w=np.array([1/r['error']**2 for r in rows]);return float(np.sum(w*[r['depth'] for r in rows])/w.sum()),float(1/np.sqrt(w.sum()))
def phase(p,duration=DURATION,**kwargs):
 rs=[]
 for n in range(-1,9):
  r=measure(EPOCH+(n+p)*PERIOD,duration,**kwargs)
  if r:r['cycle']=n;rs.append(r)
 if len(rs)<4:return None
 d,e=combine(rs);return {'phase':float(p),'depth':d,'error':e,'events':rs,'z':d/e}
prim=phase(0);odd=[r for r in prim['events'] if r['cycle']%2==0];even=[r for r in prim['events'] if r['cycle']%2==1];od,oe=combine(odd);ed,ee=combine(even)
secondary=[dict(duration_hours=d*24,**phase(.5,d)) for d in [DURATION/2,DURATION,DURATION*2]]
scan=[r for p in np.linspace(.02,.98,2001) if (r:=phase(p))]
result={'primary':prim,'odd':{'depth':od,'error':oe,'events':len(odd)},'even':{'depth':ed,'error':ee,'events':len(even)},'difference':od-ed,'difference_error':float(np.hypot(oe,ee)),'difference_sigma':float((od-ed)/np.hypot(oe,ee)),'secondary':secondary,'scan':scan,'scan_note':'2001 phase trials; fixed 7.343-hour duration, cubic baseline ±1 day, quality zero, >=4 covered events. Local z scores do not correct for phase trials or correlated noise.'}
for s in secondary:s['conditional_3sigma_upper_ppm']=max(0,s['depth'])+3*s['error']
best=max(scan,key=lambda r:r['z'])
checks=[]
for w,d in [(.6,2),(1.,2),(1.,3),(1.5,3)]:
 for pp in [.5,best['phase']]:
  rr=phase(pp,window=w,degree=d)
  checks.append(dict(window=w,degree=d,phase=pp,depth=rr['depth'],error=rr['error']))
z=np.array([rr['z'] for rr in scan]);result.update(baseline_checks=checks,scan_robust_z_scatter=float(1.4826*np.median(abs(z-np.median(z)))),scan_min_z=float(z.min()),scan_max_z=float(z.max()))
(ROOT/'docs/data/kepler-binary.json').write_text(json.dumps(result,indent=2)+'\n')
fig,axs=plt.subplots(3,1,figsize=(8,9),layout='constrained');green='#275441'
axs[0].errorbar([od,ed],[1,0],xerr=[oe,ee],fmt='o',color=green,capsize=4);axs[0].set(yticks=[0,1],yticklabels=['Even events','Odd events'],xlabel='Primary eclipse depth (ppm)',title='Do alternating transits have different depths?');axs[0].axvline(0,color='gray',lw=.7);axs[0].set_ylim(-.5,1.5)
axs[1].errorbar([s['duration_hours'] for s in secondary],[s['depth'] for s in secondary],yerr=[s['error'] for s in secondary],fmt='o',color=green,capsize=4);axs[1].axhline(0,color='gray',lw=.7);axs[1].set(xlabel='Assumed secondary duration (hours)',ylabel='Depth (ppm)',title='Half an orbit after the primary')
axs[2].plot([s['phase'] for s in scan],[s['depth'] for s in scan],color=green,lw=.8);axs[2].axhline(0,color='gray',lw=.7);axs[2].axvline(.5,color='gray',ls=':');axs[2].set(xlabel='Orbital phase (primary = 0)',ylabel='Fitted depth (ppm)',title='Search for a secondary at other orbital phases')
fig.savefig(ROOT/'docs/assets/kepler-binary.png',dpi=160)
print(json.dumps({k:v for k,v in result.items() if k not in ['primary','scan','secondary']},indent=2));print('SECONDARY',secondary);print('SCAN MAX',max(scan,key=lambda r:r['z']))

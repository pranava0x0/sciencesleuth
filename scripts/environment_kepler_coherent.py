"""Frozen out-of-transit periodic-mode explanation test, not planet validation."""
import json
from pathlib import Path
import numpy as np
from astropy.timeseries import LombScargle
from scipy.optimize import minimize_scalar
from environment_kbonus_depth import load, windows, evaluate, RAW, P, E

ROOT=Path(__file__).resolve().parents[1]

def near(t,shift=0):
    return abs((t-E-shift+P/2)%P-P/2)<.6

def poly(t):
    z=(t-np.mean(t))/(np.ptp(t)/2)
    return np.column_stack([z**k for k in range(4)])

def solve(a,y,e,mask):
    return np.linalg.lstsq(a[mask]/e[mask,None],y[mask]/e[mask],rcond=None)[0]

def prepare(qs):
    out=[]
    for q in qs:
        t=q['time'];y,e=q['series']['kbonus_psf'];scale=np.median(y);y=y/scale;e=e/scale
        a=poly(t);mask=~near(t);trend=a@solve(a,y,e,mask)
        out.append(dict(quarter=q['quarter'],t=t,y=y,e=e,poly=a,mask=mask,flat=y-trend))
    return out

def frequencies(qs):
    train=[q for q in qs if 1<=q['quarter']<=12]
    t=np.concatenate([q['t'][q['mask']] for q in train]);y=np.concatenate([q['flat'][q['mask']] for q in train]);e=np.concatenate([q['e'][q['mask']] for q in train])
    baseline=np.ptp(t);df=1/(5*baseline);grid=np.arange(.05,10+df/2,df);chosen=[];diagnostics=[]
    for k in range(12):
        ls=LombScargle(t,y,e);power=ls.power(grid,method='fast',assume_regular_frequency=True)
        for f in chosen:power[abs(grid-f)<2/baseline]=-np.inf
        i=np.argmax(power);fit=minimize_scalar(lambda f:-ls.power(f),bounds=(max(.05,grid[i]-df),min(10.,grid[i]+df)),method='bounded',options={'xatol':1e-11})
        f=float(fit.x);chosen.append(f);before=np.var(y);y=y-ls.model(t,f)
        diagnostics.append(dict(index=k+1,frequency_cycles_per_day=f,period_days=1/f,training_residual_variance_fraction=float(np.var(y)/before)))
        print(json.dumps(diagnostics[-1]),flush=True)
    return chosen,dict(quarters=[q['quarter'] for q in train],cadences=len(t),minimum_time=float(min(t)),maximum_time=float(max(t)),frequency_grid_step=df,components=diagnostics)

def fit_models(qs,freq,shift=0):
    output=[];checks=[]
    for q in qs:
        t=q['t'];mask=q['mask']&~near(t,shift)
        a=np.column_stack([q['poly']]+[v for f in freq for v in [np.sin(2*np.pi*f*(t-100)),np.cos(2*np.pi*f*(t-100))]])
        beta=solve(a,q['y'],q['e'],mask);model=a@beta;residual=q['y']-model
        baseline=q['poly']@solve(q['poly'],q['y'],q['e'],mask)
        r=residual[mask];adjacent=mask[:-1]&mask[1:]&(np.diff(t)<.03)
        corr=float(np.corrcoef(residual[:-1][adjacent],residual[1:][adjacent])[0,1])
        checks.append(dict(quarter=q['quarter'],training_cadences=int(mask.sum()),excluded_actual_transit_cadences=int(near(t).sum()),oot_variance_reduction=float(1-np.var(r)/np.var((q['y']-baseline)[mask])),residual_lag_one_correlation=corr))
        output.append(dict(quarter=q['quarter'],time=t-shift,series={'observed':(q['y'],q['e']),'predicted':(model,q['e']),'residual':(1+residual,q['e'])}))
    return output,checks

def measures(out):
    results={}
    for key in ['observed','predicted','residual']:
        ws=windows(out,key)
        results[key]=dict(all=evaluate(ws,shape='box'),late=evaluate([w for w in ws if w['quarter'] in [14,16]],shape='box'),per_event=[dict(quarter=w['quarter'],cycle=w['cycle'],**evaluate([w],shape='box')) for w in ws])
    return results

def main():
    qs=prepare(load()[0]);fs,training=frequencies(qs);models=[]
    for count in [2,6,12]:
        out,checks=fit_models(qs,fs[:count]);m=measures(out)
        quality=all(q['oot_variance_reduction']>=.2 for q in checks if q['quarter'] in [14,16])
        gate=all(m['predicted'][part]['depth_ppm']>=.5*m['observed'][part]['depth_ppm'] and abs(m['residual'][part]['depth_ppm'])<=2*m['residual'][part]['error_ppm'] for part in ['all','late'])
        models.append(dict(components=count,measurements=m,fit_checks=checks,quality_gate=quality,explanation_gate=gate))
        print(json.dumps(dict(components=count,measurements={k:{p:v[p] for p in ['all','late']} for k,v in m.items()},quality_gate=quality,explanation_gate=gate)),flush=True)
    controls=[]
    for shift in range(-10,11):
        if shift==0:continue
        out,checks=fit_models(qs,fs[:6],shift);ws=windows(out,'residual')
        # Displaced windows may have a different number of observable events.
        control=dict(shift_days=shift,events=len(ws))
        for key in ['observed','predicted','residual']:
            ww=windows(out,key);control[key]=evaluate(ww,shape='box') if ww else None
        controls.append(control)
    result=dict(target='K07833.01',training=training,models=models,shifted_controls=controls,
                caution='Frequencies selected using Q1–Q12 outside ±0.6-day transit masks; amplitudes refitted per quarter outside masked events. Late Q14/Q16 frequencies are held out, not their out-of-transit amplitude fits. Conditional errors do not calibrate correlated noise. Failure of this limited model does not exclude nonstationary stellar variability, instrumental artifacts, or blends.')
    (RAW/'coherent-result.json').write_text(json.dumps(result,indent=2)+'\n')
    # Diagnostic late event, preserving all observed points and the independently fitted prediction.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    out,_=fit_models(qs,fs[:6]);fig,axs=plt.subplots(2,1,figsize=(9,6),sharex=True)
    for ax,qnum in zip(axs,[14,16]):
        q=next(q for q in out if q['quarter']==qnum);center=E+round((np.median(q['time'])-E)/P)*P;sel=abs(q['time']-center)<1.5
        x=q['time'][sel]-center;y=q['series']['observed'][0][sel];pred=q['series']['predicted'][0][sel];base=np.median(y)
        ax.plot(x,(y/base-1)*1e6,'.',color='#637b8c',ms=3,label='Observed KBONUS')
        ax.plot(x,(pred/base-1)*1e6,color='#be652b',lw=2,label='OOT-only periodic prediction')
        ax.axvspan(-.6,.6,color='#edd8ad',alpha=.3,label='Excluded from model fit');ax.set_ylabel('Relative flux (ppm)');ax.set_title(f'Quarter {qnum}; frequencies selected in Q1–Q12')
    axs[0].legend(loc='lower right',fontsize=8);axs[1].set_xlabel('Days from published transit center');fig.suptitle('Six-mode variability model: late events withheld from frequency selection');fig.tight_layout();fig.savefig(RAW/'coherent-late-events.png',dpi=180)

if __name__=='__main__':main()

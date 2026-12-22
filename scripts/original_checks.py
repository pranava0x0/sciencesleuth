"""New sensitivity measurements from preserved observations, not discovery claims.

Run `python3 scripts/original_checks.py` for space/environment.
Run `python3 scripts/original_checks.py --documents` after shred_blind_acquire.py
for the fragment experiment. Predictions are written before answers are opened.
"""
from pathlib import Path
import csv, datetime as dt, gzip, hashlib, json, math, sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/research/original-checks'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,data):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print('RESULT '+name+' '+json.dumps(data,separators=(',',':')),flush=True)
def combine(rows):
    weights=[1/r['error']**2 for r in rows]
    return sum(w*r['depth'] for w,r in zip(weights,rows))/sum(weights),1/math.sqrt(sum(weights))
def leave_one_out(rows):
    out=[]
    for i,r in enumerate(rows):
        d,e=combine(rows[:i]+rows[i+1:])
        out.append(dict(omitted_cycle=r['cycle'],omitted_quarter=r['quarter'],depth_ppm=d,error_ppm=e,formal_z=d/e))
    return out
def space():
    from kepler_two_more import Lightcurve
    folder=ROOT/'data/evidence/kepler-two-more'
    archive=json.loads((folder/'archive.json').read_text())['koi']
    result={}
    for name in ['K02770.01','K03508.01']:
        p=folder/(name+'-lightcurve.json.gz')
        lc=json.loads(gzip.decompress(p.read_bytes()));a=archive[name]
        model=Lightcurve(lc,float(a['koi_period']),float(a['koi_time0bk']),float(a['koi_duration'])/24)
        phases={}
        for label,phase in [('primary',0),('half_period',.5)]:
            fit=model.phase(phase)
            if not fit: phases[label]=dict(available=False);continue
            rows=fit['events'];loo=leave_one_out(rows)
            weights=[1/r['error']**2 for r in rows]
            phases[label]=dict(available=True,events=rows,depth_ppm=fit['depth'],error_ppm=fit['error'],formal_z=fit['z'],
                leave_one_out=loo,min_leave_one_out_z=min(r['formal_z'] for r in loo),
                max_weight_fraction=max(weights)/sum(weights),
                heterogeneity_q=sum((r['depth']-fit['depth'])**2/r['error']**2 for r in rows),heterogeneity_df=len(rows)-1)
        result[name]=dict(input_sha256=sha(p),phases=phases)
    save('space.json',dict(question='Does one observed event carry the repeated dimming?',targets=result,
        method='Local cubic baseline plus box depth; delete each event in turn and recombine inverse-variance weights. Same fixed ephemerides and extraction as the earlier analysis.',
        limits=['This is a sensitivity analysis of already known candidates, not a new planet detection.',
        'Formal errors do not calibrate correlated noise, stellar variability or source confusion.',
        'The half-period test is a fixed phase; it does not correct a wider secondary search for multiple trials.']))
def episodes(events):
    ordered=sorted(events,key=lambda x:x['date']); groups=[]
    for r in ordered:
        day=dt.date.fromisoformat(r['date'])
        if groups and day-dt.date.fromisoformat(groups[-1][-1]['date'])==dt.timedelta(days=1):
            groups[-1].append(r)
        else: groups.append([r])
    return [dict(start=g[0]['date'],end=g[-1]['date'],days=len(g),
        noon_detected_days=sum(float(x['noon'])<5 for x in g),
        fully_missed_at_noon=all(float(x['noon'])>=5 for x in g)) for g in groups]
def environment():
    p=ROOT/'docs/data/anacostia-oxygen-monitoring.json'
    data=json.loads(p.read_text());events=data['events']
    outputs={}
    for label,chosen in [
        ('2008_2016',[r for r in events if r['date']<'2017']),
        ('2017_2025',[r for r in events if '2017'<=r['date']<'2026']),
        ('2017_2025_without_2024',[r for r in events if '2017'<=r['date']<'2026' and not r['date'].startswith('2024')]),
        ('2017_2025_strict_120_minutes',[r for r in events if '2017'<=r['date']<'2026' and r['native_longest_low_first_to_last_minutes']>=120])]:
        es=episodes(chosen)
        outputs[label]=dict(low_days=len(chosen),episodes=len(es),isolated_episodes=sum(e['days']==1 for e in es),
            multi_day_episodes=sum(e['days']>1 for e in es),longest_run_days=max([e['days'] for e in es],default=0),
            episodes_entirely_missed_at_noon=sum(e['fully_missed_at_noon'] for e in es),runs=es)
    save('environment.json',dict(question='Do many low-oxygen days represent separate episodes?',input_sha256=sha(p),groups=outputs,
        method='Group already qualified low days on consecutive calendar dates. A missing or ineligible date breaks a run. Noon detection uses the existing noon-to-12:59 median.',
        limits=['Consecutive low days need not have continuous overnight low oxygen; these are calendar runs, not independently established ecological events.',
        'Gaps split episodes and can inflate the number of runs.',
        'No new oxygen measurements or causal inference. Sensor/field disagreement in 2024 remains unresolved; that year is also excluded in a sensitivity calculation.']))
def documents():
    import numpy as np
    import zipfile
    from shred_blind_edges import costs
    from shred_blind_reconstruct import input_images,assignment_path,BASE
    cases=['real1_27','real2_56','real3_39'];predictions=[]
    config=dict(kind='mixed',shift=8)
    # This configuration was used previously. No claim of untouched holdout.
    # New question: does refusing ambiguous links improve reliability?
    for case in cases:
        ids,images=input_images(case);c,sh=costs(images,config);order=assignment_path(c)
        links=[]
        for i in range(len(ids)):
            ranking=np.argsort(c[i]);j=int(ranking[0])
            if int(np.argmin(c[:,j]))!=i:continue
            row_gap=float((c[i,ranking[1]]-c[i,j])/max(abs(c[i,ranking[1]]),1e-12))
            column=sorted(float(x) for x in c[:,j] if np.isfinite(x))
            col_gap=(column[1]-column[0])/max(abs(column[1]),1e-12)
            links.append(dict(left=ids[i],right=ids[j],margin=min(row_gap,col_gap),vertical_shift=int(sh[i,j])))
        pred=dict(case=case,fragments=len(ids),ids=ids,
            full_path=[[ids[a],ids[b]] for a,b in zip(order[:-1],order[1:])],
            reciprocal_links=links,input_sha256={s:sha(BASE/'inputs'/case/(s+'.png')) for s in ids})
        path=OUT/(case+'-prediction.json');path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(pred,indent=2)+'\n')
        predictions.append((pred,path))
    # ALL predictions exist before reading ANY answer order.
    reports=[]
    with zipfile.ZipFile(BASE/'DocDataset.zip') as source:
        for pred,path in predictions:
            truth=source.read('DocDataset/stripes/'+pred['case']+'/order.txt').decode().split()
            assert len(set(truth))==len(truth) and set(truth)==set(pred['ids'])
            actual=set(zip(truth[:-1],truth[1:]));levels=[]
            for margin in [0,.05,.1,.2,.3,.5]:
                links=[r for r in pred['reciprocal_links'] if r['margin']>=margin]
                levels.append(dict(minimum_margin=margin,proposed=len(links),
                    correct=sum((r['left'],r['right']) in actual for r in links),
                    links=[dict(**r,correct=(r['left'],r['right']) in actual) for r in links]))
            reports.append(dict(case=pred['case'],possible_joins=len(actual),
                full_path_correct=sum(tuple(x) in actual for x in pred['full_path']),
                prediction_sha256=sha(path),thresholds=levels))
    save('documents.json',dict(question='Can ambiguous fragment joins be left blank?',source='https://www.ece.lsu.edu/xinli/DocReassembly/index.html',
        archive_sha256=sha(BASE/'DocDataset.zip'),cases=reports,
        method='Existing mixed boundary cost, shift ±8 pixels. Retain only reciprocal cheapest links; require both row and column alternatives to be worse by the specified fractional margin.',
        limits=['These three benchmark puzzles and earlier aggregate scores were already examined. This is an exploratory method comparison, not an untouched validation set.',
        'All six thresholds were fixed in code before this run; no threshold is selected as a reliable operating point from these same scores.',
        'The authors supplied upright, segmented fragments. No recovered text or new historical fact is claimed.',
        'No OCR, inpainting, source image redistribution, or published solver code is used.']))
if __name__=='__main__':
    if '--documents' in sys.argv: documents()
    else: space();environment()

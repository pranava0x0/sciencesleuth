"""Reference-assisted placement of physical shreds and an edge-neighbor test.
The original supplies registration; the edge matcher receives aligned strip
pixels without the reference horizontal ordering.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
import json
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';OUT=ROOT/'docs'
def segment():
    strips=[];info=[]
    for sheet,name in enumerate(['unshred-scanned.jpg','unshred-scanned1.jpg']):
        im=np.array(Image.open(RAW/name).resize((2560,3904)),dtype=np.int16)
        crop=im[180:3700,40:2500]
        paper=(crop[:,:,0]-crop[:,:,2]<22)&(crop[:,:,1]-crop[:,:,2]<22)&(crop[:,:,2]>155)
        paper=ndimage.binary_closing(paper,structure=np.ones((18,1)))
        paper[:650]=0;paper[2800:]=0
        lab,n=ndimage.label(paper);objs=ndimage.find_objects(lab)
        comps=[]
        for i,sl in enumerate(objs):
            area=np.count_nonzero(lab[sl]==i+1)
            if area>90000 and sl[0].stop-sl[0].start>1800:comps.append((sl[1].start,i+1,sl,area))
        for j,(x0,label,sl,area) in enumerate(sorted(comps)):
            mask=lab==label;ys=np.arange(mask.shape[0]);left=np.argmax(mask,axis=1);right=mask.shape[1]-1-np.argmax(mask[:,::-1],axis=1);valid=mask.sum(axis=1)>30
            width=int(np.median((right-left)[valid]));vy=ys[valid];vl=left[valid]
            left=np.interp(ys,vy,vl)
            for edge,sel in [('top',vy<vy.min()+300),('bottom',vy>vy.max()-300)]:
                coef=np.polyfit(vy[sel],vl[sel],1);outside=ys<vy.min() if edge=='top' else ys>vy.max()
                left[outside]=np.polyval(coef,ys[outside])
            xx=left[:,None]+np.linspace(2,width-2,width-4)[None,:]
            yy=np.broadcast_to(ys[:,None],xx.shape)
            rgb=np.stack([ndimage.map_coordinates(crop[:,:,k].astype(float),[yy,xx],order=1,mode='nearest') for k in range(3)],axis=-1).astype(np.uint8)
            strips.append(rgb);info.append(dict(id=f'{sheet}-{j:02}',sheet=sheet,index=j,x=x0,width=width,area=int(area)))
    (RAW/'shreds').mkdir(exist_ok=True)
    for i,s in enumerate(strips):Image.fromarray(s).save(RAW/f'shreds/{i:02}.png')
    (RAW/'shred-segments.json').write_text(json.dumps(info,indent=2))
    print('segments',len(strips),[(x['id'],x['width']) for x in info])
    preview=Image.new('RGB',(sum(s.shape[1] for s in strips)+8*len(strips),3520),'#dddddd');x=0
    for i,s in enumerate(strips):preview.paste(Image.fromarray(s),(x,0));x+=s.shape[1]+8
    preview.thumbnail((1400,1600));preview.save(RAW/'shred-segments-preview.jpg')
    return strips


# The registration reference is supplied by the source archive. It provides
# orientation, scale and vertical alignment. Horizontal positions score the
# edge matcher only; the matcher never receives those positions.
def register():
    from scipy.signal import fftconvolve
    ref=1-np.array(Image.open(RAW/'unshred-original.png').convert('L').resize((450,555)))/255.
    ref=ndimage.gaussian_filter(ref,.45)
    results=[]
    for idx in range(30):
        ink=1-np.array(Image.open(RAW/f'shreds/{idx:02}.png').convert('L'))/255.
        choices=[]
        for flip in [False,True]:
            b=ink[::-1,::-1] if flip else ink
            crop=b[900:2500,5:-5]
            for scale in np.arange(2.20,2.251,.005):
                t=ndimage.gaussian_filter(ndimage.zoom(crop,(.5/scale,.5/scale),order=1),.45)
                h,w=t.shape;t=t-t.mean();ss=np.sum(t*t)
                c=fftconvolve(ref,t[::-1,::-1],mode='valid')
                ones=np.ones(t.shape);sm=fftconvolve(ref,ones,mode='valid');sq=fftconvolve(ref*ref,ones,mode='valid')
                c/=np.sqrt(np.maximum(1e-9,sq-sm*sm/(h*w))*ss)
                y,x=np.unravel_index(np.argmax(c),c.shape)
                choices.append(dict(id=idx,flipped=flip,scale=float(scale),score=float(c[y,x]),x=int(x),y=int(y)))
        results.append(max(choices,key=lambda r:r['score']))
    (RAW/'shred-registration.json').write_text(json.dumps(results,indent=2))
    return results

def experiment():
    import itertools,hashlib
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    regs=json.loads((RAW/'shred-registration.json').read_text())
    # Low-score outer strips are retained in the archive but excluded from
    # claimed ordering: their little/no text does not establish a unique match.
    regs=[r for r in regs if r['score']>=.4]
    strips=[]
    canvas=np.full((1110,900,3),230,dtype=np.uint8)
    for r in regs:
        im=np.array(Image.open(RAW/f"shreds/{r['id']:02}.png"))
        if r['flipped']:im=im[::-1,::-1]
        scale=r['scale'];width=int(round(im.shape[1]/scale))
        yy=np.arange(1110)*scale + 900-2*r['y']*scale
        xx=np.arange(width)*scale
        yy,xx=np.broadcast_arrays(yy[:,None],xx[None,:])
        a=np.stack([ndimage.map_coordinates(im[:,:,c],[yy,xx],order=1,mode='constant',cval=255) for c in range(3)],-1).astype(np.uint8)
        strips.append(a)
        x=int(round(2*r['x']-5/scale));lo=max(0,x);hi=min(900,x+width)
        canvas[:,lo:hi]=a[:,lo-x:hi-x]
    Image.fromarray(canvas).save(OUT/'assets/shreds-reference-aligned.jpg',quality=93)
    # Edge ink continuity: no language model, original pixels or horizontal
    # reference coordinates enter this cost calculation.
    ink=[1-np.mean(a.astype(float),axis=2)/255 for a in strips]
    costs=np.full((len(ink),len(ink)),np.inf)
    for i,a in enumerate(ink):
        right=ndimage.gaussian_filter1d(a[150:950,-3:].mean(axis=1),.7);right-=np.median(right);right/=max(np.linalg.norm(right),1e-9)
        for j,b in enumerate(ink):
            if i==j:continue
            left=ndimage.gaussian_filter1d(b[150:950,:3].mean(axis=1),.7);left-=np.median(left);left/=max(np.linalg.norm(left),1e-9)
            costs[i,j]=min(float(np.mean((right[6:-6]-np.roll(left,dy)[6:-6])**2)) for dy in range(-5,6))
    order=sorted(range(len(regs)),key=lambda i:regs[i]['x'])
    successor=dict(zip(order[:-1],order[1:]));chosen=np.argmin(costs,axis=1)
    baseline=sum(chosen[i]==j for i,j in successor.items())
    # Review check, 20 December 2026. Where the true neighbour ranks among the 27
    # choices shows whether 0/27 is chance or a systematic fault, and repeating
    # the same cost with the three compared columns moved inward shows how much
    # the outermost pixels matter. These reruns were made with the answer known;
    # they describe the baseline's fragility and are not better scores.
    true_ranks=sorted(int(np.where(np.argsort(costs[i])==j)[0][0])+1 for i,j in successor.items())
    def inset_correct(inset):
        c=np.full((len(ink),len(ink)),np.inf)
        for i,a in enumerate(ink):
            w=a.shape[1];right=ndimage.gaussian_filter1d(a[150:950,w-inset-3:w-inset].mean(axis=1),.7);right-=np.median(right);right/=max(np.linalg.norm(right),1e-9)
            for j,b in enumerate(ink):
                if i==j:continue
                left=ndimage.gaussian_filter1d(b[150:950,inset:inset+3].mean(axis=1),.7);left-=np.median(left);left/=max(np.linalg.norm(left),1e-9)
                c[i,j]=min(float(np.mean((right[6:-6]-np.roll(left,dy)[6:-6])**2)) for dy in range(-5,6))
        pick=np.argmin(c,axis=1);return int(sum(pick[i]==j for i,j in successor.items()))
    inset_check={str(k):inset_correct(k) for k in (0,1,2,3)}
    assert inset_check['0']==int(baseline)
    # Withhold three actual fragments after registration, leaving visible gaps.
    withheld=[5,12,28]
    missing=canvas.copy()
    missing_mask=np.zeros((1110,900),dtype=bool)
    for r,a in zip(regs,strips):
        if r['id'] not in withheld:continue
        x=int(round(2*r['x']-5/r['scale']));lo=max(0,x);hi=min(900,x+a.shape[1])
        missing[:,lo:hi]=[230,230,230];missing_mask[:,lo:hi]=True
    original=np.array(Image.open(RAW/'unshred-original.png').convert('L'))<128
    erased_ink=int(np.count_nonzero(original&missing_mask));total_ink=int(original.sum())
    Image.fromarray(missing).save(OUT/'assets/shreds-missing.jpg',quality=93)
    # Compare the real neighbor and the baseline's incorrect selection.
    i=order[5];j=successor[i];alternative=int(chosen[i])
    pair=np.concatenate([strips[i],strips[j]],axis=1);wrong=np.concatenate([strips[i],strips[alternative]],axis=1)
    fig,axs=plt.subplots(1,2,figsize=(8,7))
    for ax,a,title in zip(axs,[pair,wrong],['Reference order','Edge matcher’s choice']):
        ax.imshow(a[380:650]);ax.axvline(strips[i].shape[1]-.5,color='#b54225',lw=1);ax.axis('off');ax.set_title(title,fontsize=12)
    fig.tight_layout();fig.savefig(OUT/'assets/shreds-joins.png',dpi=180);plt.close(fig)
    # Actual scan preview, no synthesized page content.
    scans=[]
    for name in ['unshred-scanned.jpg','unshred-scanned1.jpg']:
        a=Image.open(RAW/name);a.thumbnail((600,950));scans.append(a)
    preview=Image.new('RGB',(sum(a.width for a in scans),max(a.height for a in scans)),'white');x=0
    for a in scans:preview.paste(a,(x,0));x+=a.width
    preview.save(OUT/'assets/shreds-scans.jpg',quality=90)
    result=dict(source='https://github.com/RazvanRanca/UnShredder',scanned_strips=30,scored_strips=len(regs),registration_assistance='Known original supplies orientation, scale and vertical alignment. Edge matching uses only registered strip pixels; original x positions define scoring order. This is not blind page recovery.',excluded_ids=[r['id'] for r in json.loads((RAW/'shred-registration.json').read_text()) if r['score']<.4],correct_best_neighbors=int(baseline),total_testable_neighbors=len(successor),chance_expected_correct=len(successor)/(len(regs)-1),true_neighbor_median_rank=float(np.median(true_ranks)),posthoc_edge_inset_check=dict(note='Correct neighbours when the three compared columns start this many pixels inside each cut edge. Rerun after the result was known; not a replacement score.',correct_by_inset_pixels=inset_check),withheld_ids=withheld,erased_reference_ink_pixels=erased_ink,total_reference_ink_pixels=total_ink,erased_ink_percent=100*erased_ink/total_ink,example=dict(left_id=regs[i]['id'],true_right_id=regs[j]['id'],false_right_id=regs[alternative]['id']),registration=regs,input_sha256={name:hashlib.sha256((RAW/name).read_bytes()).hexdigest() for name in ['unshred-original.png','unshred-scanned.jpg','unshred-scanned1.jpg']},limits='One public benchmark page, not recovered criminal evidence. Threshold .4 is a registration selection, not calibrated confidence. The baseline failed on all tested neighbors, and ranked the expected neighbor worse than a random pick would on average, which points to the compared edge columns holding little page content. The expected order comes from this registration, not from an answer key supplied with the scans. Cropping, residual skew and lost edge pixels can contribute; this does not evaluate the source author’s algorithm. No text has been invented to fill gaps.')
    (OUT/'data/shredded.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if not isinstance(v,(dict,list))})

if __name__=='__main__':
    segment();register();experiment()

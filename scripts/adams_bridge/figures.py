"""Draw the page's two pictures: the same place seen four ways, and the height of the ridge along its length."""
import glob,os,sys,numpy as np
from PIL import Image,ImageDraw,ImageFont
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
from depth import load,X,Y,ROOT
A=os.path.join(ROOT,'docs/assets/')
F=lambda n,b=False:ImageFont.truetype(os.path.join(matplotlib.get_data_path(),'fonts/ttf/DejaVuSans%s.ttf'%('-Bold' if b else '')),n)
S=slice(60,800)      # rows shown: the chain and the sea on both sides
def n(a,l,h):return (np.clip((np.nan_to_num(a,nan=l)-l)/(h-l),0,1)*255).astype('u1')
def panels():
    z=np.load(glob.glob('w/LT05*_20090303_*')[0]);lo=lambda b:np.nanpercentile(z[b],1)
    vis=np.dstack([n(z[b],lo(b),lo(b)+.1) for b in('red','green','blue')]);ir=np.dstack([n(z['swir'],0,.3)]*3)
    r=np.load('s1_vv.npy');rad=np.dstack([n(r,np.nanpercentile(r,30),np.nanpercentile(r,97))]*3)
    d=(plt.get_cmap('viridis')(np.clip((load()+8)/8,0,1))[...,:3]*255).astype('u1');d[load()>0]=(245,238,215)
    return [('Visible light','Landsat 5, 3 March 2009. Sand under water shows.',vis),('Infrared','Same moment. Only dry sand shows.',ir),
            ('Radar','Sentinel-1, 14 March 2020. Dry sand and rough water.',rad),('Laser depth map','ICESat-2, 2018 to 2023. Yellow is shallow, purple is 8 m or deeper.',d)]
def views(cols,w,out,fs):
    P=panels();h=int(w*740/1200);cap=int(fs*3.4);W=cols*w+(cols-1)*20;R=len(P)//cols
    im=Image.new('RGB',(W,R*(h+cap)),'white');D=ImageDraw.Draw(im)
    for i,(t,s,a) in enumerate(P):
        x,y=(i%cols)*(w+20),(i//cols)*(h+cap)
        D.text((x,y+4),t,fill='#1b1b1b',font=F(fs,True));D.text((x,y+4+int(fs*1.4)),s,fill='#444',font=F(int(fs*.82)))
        p=Image.fromarray(a[S]).resize((w,h),Image.LANCZOS);im.paste(p,(x,y+cap-4))
        if i==0:
            q=ImageDraw.Draw(im);f=F(int(fs*.85),True)
            for tx,ty,s in((.02,.02,'INDIA (Rameswaram)'),(.98,.36,'SRI LANKA (Mannar)'),(.98,.05,'Palk Bay'),(.02,.88,'Gulf of Mannar')):
                b=q.textlength(s,font=f);px=x+(tx*w if tx<.5 else tx*w-b);q.text((px,y+cap+ty*h),s,fill='white',font=f,stroke_width=2,stroke_fill='#222')
            km=10*w/36;q.line((x+w-km-20,y+cap+h-24,x+w-20,y+cap+h-24),fill='white',width=5);q.text((x+w-km-20,y+cap+h-30-fs),'10 km',fill='white',font=f)
    im.save(A+out,quality=86,optimize=True);print(out,im.size,os.path.getsize(A+out)//1024,'KB')
def crest():
    z=load();ok=(X>329600)&(X<355900);c=np.array([z[Y<1013500][:,j].max() for j in np.where(ok)[0]]);k=(X[ok]-329600)/1000
    for mobile in(0,1):
        plt.rcParams.update({'font.size':15 if mobile else 14,'svg.hashsalt':'adams-bridge','svg.fonttype':'path'})
        f,a=plt.subplots(figsize=(6.4,6) if mobile else (13,4.6))
        a.fill_between(k,-3.2,0,color='#cfe3ee');a.fill_between(k,-3.2,c,color='#d9c08a');a.plot(k,c,color='#7a5c1e',lw=1.6)
        a.axhline(0,color='#2f5d8a',lw=1.5);a.axhline(-2,color='#a23b2a',lw=1.5,ls='--')
        a.text(.3 if mobile else .2,1.25,'Average sea level today = 0',color='#2f5d8a');a.text(.3,-2.55,'Sea 2 m lower:\nunbroken on this map' if mobile else 'Sea 2 m lower: unbroken on this map',color='#a23b2a',va='center' if mobile else 'baseline')
        a.set_ylim(-3.2,1.9);a.set_xlim(0,k.max());a.set_ylabel('Height of the ridge top (metres)');a.set_xlabel('Kilometres east from the Indian end')
        for s in('top','right'):a.spines[s].set_visible(False)
        f.tight_layout();f.savefig(A+'adams-bridge-crest%s.svg'%('-mobile' if mobile else ''),metadata={'Date':None});plt.close(f)
def dates():
    im=Image.new('RGB',(1200,1380),'black');D=ImageDraw.Draw(im)
    for i,(pat,t) in enumerate((('LT05*_19880206_','February 1988'),('LT05*_20060207_','February 2006'),('S2*_20260320_','March 2026'))):
        a=np.load(glob.glob('w/'+pat+'*')[0])['nir'];im.paste(Image.fromarray(n(a-np.nanmedian(a),0,.3)[240:700]),(0,460*i))
        D.text((760,460*i+24),t,fill='white',font=F(44,True))
    im.save(A+'adams-bridge-three-dates.jpg',quality=86,optimize=True)
if __name__=='__main__':
    dates()
    views(2,800,'adams-bridge-four-views.jpg',24);views(1,900,'adams-bridge-four-views-mobile.jpg',32);crest()

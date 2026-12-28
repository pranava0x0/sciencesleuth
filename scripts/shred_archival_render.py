"""Render frozen poses from original photo pixels, with unknown gaps left gray.

Research visualization only. Affine resampling and masking do not generate text.
Overlapping mask pixels are marked red so one source cannot silently hide another.
"""
import json,hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import affine_transform
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shred_archival_contact import canonical,down,turn,OUT
from shred_archival_geometry import BASE,mask
P=np.array([[0,1],[1,0]])
def source(item):
 r=np.asarray(Image.open(BASE/'fragments'/item/'1r.jpg').convert('RGB'));v=np.asarray(Image.open(BASE/'fragments'/item/'1v.jpg').convert('RGB'))[:,::-1];m=mask(BASE/'fragments'/item/'1r.jpg');vm=mask(BASE/'fragments'/item/'1v.jpg')[:,::-1]
 cal=json.loads((OUT/'front-back-calibration.json').read_text());f=next(x for x in cal['records'] if x['item']==item);mat=np.array(f['matrix']);t=np.array(f['translation']);inv=np.linalg.inv(mat.T)
 vb=np.stack([affine_transform(v[:,:,i],P@inv@P,offset=-P@inv@t,output_shape=r.shape[:2],order=1,cval=245) for i in range(3)],axis=2);vm=affine_transform(vm.astype(float),P@inv@P,offset=-P@inv@t,output_shape=m.shape,order=0)>.5
 yy,xx=np.where(m);box=(slice(yy.min(),yy.max()+1),slice(xx.min(),xx.max()+1));return [r[box],vb[box]],[m[box],vm[box]]
def compose(ar,br,am,bm,na,nb,c):
 # Geometry is expressed in the already-frozen coarse grid. Render at 2x that
 # grid directly from source RGB to retain the long scan's public resolution.
 angle=np.deg2rad(c['angle_degrees']);rot=np.array([[np.cos(angle),np.sin(angle)],[-np.sin(angle),np.cos(angle)]]);flip=np.diag([-1,1]) if c['reflection'] else np.eye(2);rf=rot@flip
 center=np.array([na[1]-1,na[0]-1])/2;rotshape=turn(np.ones(na,bool),c['angle_degrees'],c['reflection']).shape;cout=np.array([rotshape[1]-1,rotshape[0]-1])/2
 ma=2*rf@np.diag([(na[1]-1)/(ar.shape[1]-1),(na[0]-1)/(ar.shape[0]-1)]);ta=2*(cout+np.array(c['translation_grid_xy'])-rf@center)
 mb=2*np.diag([(nb[1]-1)/(br.shape[1]-1),(nb[0]-1)/(br.shape[0]-1)]);tb=np.zeros(2)
 corners=[]
 for im,m,t in [(ar,ma,ta),(br,mb,tb)]:corners.extend((np.array([[0,0],[im.shape[1]-1,0],[0,im.shape[0]-1],[im.shape[1]-1,im.shape[0]-1]])@m.T+t).tolist())
 corners=np.array(corners);origin=np.floor(corners.min(0))-10;end=np.ceil(corners.max(0))+11;shape=tuple((end-origin).astype(int)[::-1]);canvas=np.ones((*shape,3),np.uint8)*235;occupied=np.zeros(shape,bool);overlap=np.zeros(shape,bool);abox=None
 for name,im,m,t,mask0 in [('B',br,mb,tb,bm),('A',ar,ma,ta,am)]:
  inv=np.linalg.inv(m);offset=inv@(origin-t);mm=affine_transform(mask0.astype(float),P@inv@P,offset=P@offset,output_shape=shape,order=0)>.5
  rgb=np.stack([affine_transform(im[:,:,i],P@inv@P,offset=P@offset,output_shape=shape,order=1,cval=235) for i in range(3)],axis=2);overlap|=occupied&mm;canvas[mm]=rgb[mm];occupied|=mm
  if name=='A':ys,xs=np.where(mm);abox=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]
 canvas[overlap]=[210,60,70];return canvas,abox,dict(a_matrix=ma.tolist(),a_translation=ta.tolist(),b_matrix=mb.tolist(),canvas_origin=origin.tolist(),canvas_shape=[int(n) for n in shape],overlap_visualized_pixels=int(overlap.sum()))
def render(name,result_dir=OUT):
 p=result_dir/(name+'-assessment.json');record=json.loads(p.read_text());cfg=record['config'];c=record['best_front_pose_and_transferred_back'];ams,avs,sa=canonical(cfg['a']);bms,bvs,sb=canonical(cfg['b']);na=down(ams,sa).shape;nb=down(bms,sb).shape;aa,am=source(cfg['a']);bb,bm=source(cfg['b']);fig,axs=plt.subplots(2,2,figsize=(11,15));transforms=[]
 for face in range(2):
  aface=1-face if c['reflection'] else face
  im,box,tr=compose(aa[aface],bb[face],am[aface],bm[face],na,nb,c);transforms.append(tr)
  if face==1:im=im[:,::-1];box=[im.shape[1]-1-box[2],box[1],im.shape[1]-1-box[0],box[3]]
  Image.fromarray(im).save(result_dir/(name+('-front-pixels.png' if face==0 else '-reverse-pixels.png')))
  axs[0,face].imshow(im);axs[0,face].set_title('Physical front: original source photographs' if face==0 else 'Physical reverse; same geometric pose');axs[0,face].axis('off');axs[1,face].imshow(im);axs[1,face].set_xlim(max(0,box[0]-60),min(im.shape[1],box[2]+60));axs[1,face].set_ylim(min(im.shape[0],box[3]+60),max(0,box[1]-60));axs[1,face].set_title('Detail; gray is unknown, red is mask overlap');axs[1,face].axis('off')
 fig.suptitle(name.replace('_',' ')+' — original pixels under frozen pose; no reconstructed words',fontsize=12);fig.tight_layout();fig.savefig(result_dir/(name+'-source-pixel-comparison.png'),dpi=150);plt.close(fig)
 (result_dir/(name+'-render.json')).write_text(json.dumps(dict(assessment_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),method='Affine resampling of original RGB photos, masked paper only. Gray gaps retained; overlap markedred. When the fitted geometry reflects A, its opposite photographed face is displayed to preserve physical sidedness. Reverse whole canvas reflected solely for readable physical viewing; no independent alignment.',transforms=transforms),indent=2)+'\n')
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--v2',action='store_true');args=p.parse_args()
 for name in ['known_control','proposed_letter_join']:render(name,OUT/'verification-v2' if args.v2 else OUT)

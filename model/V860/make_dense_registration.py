import cv2,json,numpy as np,hashlib
from pathlib import Path
P=Path('/mnt/data/V858'); ref_path=Path('/mnt/data/ariadne_greek_goddess_turnaround.png')
ref=cv2.imread(str(ref_path)); assert ref is not None
sha=hashlib.sha256(ref_path.read_bytes()).hexdigest()
reg=json.load(open('/mnt/data/V857/registration.json'))
# Refresh source coordinates against the V857 native body surface using the raycast probe.
probe=json.load(open('/mnt/data/V858/ray_probe.json')); hit={(x['view'],x['label']):x for x in probe}
for v in reg['views']:
 for pt in v['points']:
  q=hit.get((v['azimuth'],pt['label']))
  if q and q['hit'] is not None: pt['source']=[float(q['hit'][0]),float(q['hit'][1])]
# Build low-resolution, face-only masks from the approved front/side panels. These are pixel-derived masks,
# not upscaled detail. Crops are from the front and true profile panels only.
front_box=(235,70,370,235); side_box=(620,70,780,245)
def skin_mask(box,poly):
 x1,y1,x2,y2=box; crop=ref[y1:y2,x1:x2]; hsv=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV)
 m=cv2.inRange(hsv,np.array([0,18,120]),np.array([25,180,255]))
 roi=np.zeros(m.shape,np.uint8);cv2.fillPoly(roi,[np.array(poly,np.int32)],255);m=cv2.bitwise_and(m,roi)
 m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8),iterations=2)
 return m,x1,y1
fm,fx,fy=skin_mask(front_box,[[28,54],[45,42],[70,42],[95,43],[116,53],[120,78],[116,105],[105,130],[86,147],[68,145],[48,132],[35,112],[28,86]])
sm,sx,sy=skin_mask(side_box,[[27,54],[48,42],[75,42],[95,50],[91,72],[70,87],[46,102],[35,124],[43,145],[63,150],[83,142],[99,125],[108,98],[103,72]])
# Current V857 body-only masks. Alpha channel is the exact rendered body silhouette.
def alpha_mask(path):
 im=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
 if im is None: raise RuntimeError(path)
 return (im[:,:,3]>127).astype(np.uint8)*255
mf=alpha_mask(P/'front_body_mask.png'); ms=alpha_mask(P/'side_body_mask.png')
trans={'front':{'scale':3.55,'ta':(306,145),'sa':(400.5,329)},'side':{'scale':3.55,'ta':(682,140),'sa':(350,320)}}
def tmap(x,y,key):
 tr=trans[key]; return np.array(tr['sa'])+tr['scale']*(np.array([x,y],float)-np.array(tr['ta'],float))
# Dense contour constraints: 2D target skin boundary samples at native source resolution, snapped only to
# the nearest current body silhouette pixel on the corresponding scanline.
new_front=[]
for yy in range(120,202,3):
 row= fm[yy-fy,:]
 xs=np.where(row>0)[0]
 if len(xs)<4: continue
 for side_name,tx in [('L',int(xs.min()+fx)),('R',int(xs.max()+fx))]:
  q=tmap(tx,yy,'front'); ym=int(round(q[1]));
  if not (260<=ym<=535): continue
  best=None
  for dy in range(-3,4):
   y2=ym+dy
   if y2<0 or y2>=800: continue
   xlo,xhi=(250,400) if side_name=='L' else (400,550)
   xx=np.where(mf[y2,xlo:xhi]>0)[0]
   if len(xx)==0: continue
   sx0=(xlo+int(xx.min())) if side_name=='L' else (xlo+int(xx.max()))
   dist=(sx0-q[0])**2+(y2-q[1])**2
   if best is None or dist<best[0]: best=(dist,sx0,y2)
  if best is None: continue
  dist,srcx,srcy=best
  if dist>65**2: continue
  new_front.append({'label':f'contour.front.{side_name}.{yy}','source':[float(srcx),float(srcy)],'target':[float(q[0]),float(q[1])],'anchor':False,'weight':0.28})
new_side=[]
for yy in range(120,198,3):
 row=sm[yy-sy,:]
 xs=np.where(row>0)[0]
 if len(xs)<3: continue
 tx=int(xs.min()+sx); q=tmap(tx,yy,'side'); ym=int(round(q[1]))
 if not (260<=ym<=535): continue
 best=None
 for dy in range(-3,4):
  y2=ym+dy
  if y2<0 or y2>=800: continue
  xlo,xhi=270,420
  xx=np.where(ms[y2,xlo:xhi]>0)[0]
  if len(xx)==0: continue
  srcx=xlo+int(xx.min());dist=(srcx-q[0])**2+(y2-q[1])**2
  if best is None or dist<best[0]:best=(dist,srcx,y2)
 if best is None:continue
 dist,srcx,srcy=best
 if dist>70**2:continue
 new_side.append({'label':f'contour.side.profile.{yy}','source':[float(srcx),float(srcy)],'target':[float(q[0]),float(q[1])],'anchor':False,'weight':0.28})
reg['views'][0]['points'].extend(new_front);reg['views'][1]['points'].extend(new_side)
reg['iteration']=3;reg['method']='front+side two-view ARAP with manual semantic landmarks plus OpenCV skin-mask contour scanlines; no oblique reference'
reg['source_candidate']='/mnt/data/V857/V856_face_two_view_candidate_NOT_FINAL.blend'
reg['source_candidate_sha256']=hashlib.sha256(Path(reg['source_candidate']).read_bytes()).hexdigest()
reg['reference_sha256']=sha;reg['reference_file']=str(ref_path)
reg['dense_contour_evidence']={'front_skin_mask_pixels':int(cv2.countNonZero(fm)),'side_skin_mask_pixels':int(cv2.countNonZero(sm)),'front_contour_constraints':len(new_front),'side_profile_constraints':len(new_side),'target_resolution_native':list(ref.shape[1::-1]),'upsampling_used_for_measurement':False}
(P/'registration_dense.json').write_text(json.dumps(reg,indent=2))
print(json.dumps(reg['dense_contour_evidence'],indent=2));print('point totals',len(reg['views'][0]['points']),len(reg['views'][1]['points']))
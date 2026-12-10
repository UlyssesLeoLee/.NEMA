import cv2,json,numpy as np
from pathlib import Path
P=Path('/mnt/data/V860'); reg=json.load(open(P/'registration.json'))
for v in reg['views']:
 key='front' if v['azimuth']==0 else 'side'
 a=cv2.imread(f'/mnt/data/V859/{key}.png',0); b=cv2.imread(f'/mnt/data/V860/{key}.png',0)
 pts=[p for p in v['points'] if not p['anchor']]
 p0=np.array([x['source'] for x in pts],np.float32).reshape(-1,1,2)
 q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p0,None,winSize=(31,31),maxLevel=3)
 back,s2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,winSize=(31,31),maxLevel=3)
 ok=(s[:,0]>0)&(s2[:,0]>0)&(np.linalg.norm(back[:,0]-p0[:,0],axis=1)<1.5)
 img=cv2.cvtColor(b,cv2.COLOR_GRAY2BGR)
 for i,pt in enumerate(pts):
  if not ok[i]:continue
  cur=tuple(np.round(q[i,0]).astype(int)); tar=tuple(np.round(pt['target']).astype(int))
  iscont=pt['label'].startswith('contour')
  cv2.circle(img,cur,2 if iscont else 4,(255,130,0),-1,cv2.LINE_AA)
  cv2.circle(img,tar,2 if iscont else 4,(0,255,0),-1,cv2.LINE_AA)
  cv2.line(img,cur,tar,(0,0,255),1,cv2.LINE_AA)
 # Draw continuous front contour lines, using transformed target and flow-tracked current points.
 for side_name in (['L','R'] if key=='front' else ['profile']):
  group=[(i,x) for i,x in enumerate(pts) if x['label'].startswith('contour.'+('front.'+side_name if key=='front' else 'side.profile')) and ok[i]]
  group.sort(key=lambda z:z[1]['label'])
  if len(group)>2:
   cur=np.array([q[i,0] for i,x in group],np.int32).reshape(-1,1,2)
   tar=np.array([x['target'] for i,x in group],np.int32).reshape(-1,1,2)
   cv2.polylines(img,[cur],False,(255,130,0),2,cv2.LINE_AA)
   cv2.polylines(img,[tar],False,(0,255,0),2,cv2.LINE_AA)
 cv2.putText(img,'Green=2D target  Blue=tracked V860 surface  Red=residual',(18,28),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,255),2,cv2.LINE_AA)
 cv2.imwrite(str(P/f'{key}_opencv_target_overlay.png'),img)
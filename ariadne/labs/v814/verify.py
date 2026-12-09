"""Same-camera tracked residual gate; diagnostic only."""
import sys,json,cv2,numpy as np
from pathlib import Path
reg=json.loads(Path(sys.argv[1]).read_text());a=cv2.imread(sys.argv[2],0);b=cv2.imread(sys.argv[3],0)
if a is None or b is None or a.shape!=b.shape:raise RuntimeError("missing or mismatched renders")
p=np.array([r["source"] for r in reg["points"]],np.float32).reshape(-1,1,2);t=np.array([r["target"] for r in reg["points"]])
q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,None,winSize=(31,31),maxLevel=3)
back,ss,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,winSize=(31,31),maxLevel=3)
ok=(s[:,0]>0)&(ss[:,0]>0)&(np.linalg.norm(back[:,0]-p[:,0],axis=1)<1.5)&np.array([not r["anchor"] for r in reg["points"]])
if ok.sum()<6:raise RuntimeError("insufficient stable non-anchor points")
e0=float(np.sqrt(np.mean(np.sum((p[:,0][ok]-t[ok])**2,axis=1))));e1=float(np.sqrt(np.mean(np.sum((q[:,0][ok]-t[ok])**2,axis=1))))
report=dict(stable=int(ok.sum()),before_rms=e0,after_rms=e1,accepted=bool(e1<e0*.98),art_approved=False,scope="optical flow of manually assigned points, not independent landmark detection")
Path(sys.argv[4]).write_text(json.dumps(report,indent=2))
if not report["accepted"]:raise RuntimeError("no target residual gain")

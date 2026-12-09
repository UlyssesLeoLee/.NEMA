"""Same-camera diagnostic image feedback on actual reimported candidate, not an art gate."""
import sys,json,cv2,numpy as np
from pathlib import Path
r,baseline,candidate,out=map(Path,sys.argv[1:]);reg=json.loads(r.read_text());report={}
for v in reg["views"]:
    key="front" if v["azimuth"]==0 else "side"
    a=cv2.imread(str(baseline/(key+".png")),0);b=cv2.imread(str(candidate/(key+".png")),0)
    assert a is not None and b is not None and a.shape==b.shape==(800,800)
    pts=[p for p in v["points"] if not p["anchor"]]
    p=np.array([x["source"] for x in pts],np.float32).reshape(-1,1,2);target=np.array([x["target"] for x in pts],float)
    q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,None,winSize=(31,31),maxLevel=3)
    back,s2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,winSize=(31,31),maxLevel=3)
    ok=(s[:,0]>0)&(s2[:,0]>0)&(np.linalg.norm(back[:,0]-p[:,0],axis=1)<1.5)
    if ok.sum()<4:report[key]=dict(stable=int(ok.sum()),accepted=False);continue
    e0=float(np.sqrt(np.mean(np.sum((p[:,0][ok]-target[ok])**2,axis=1))));e1=float(np.sqrt(np.mean(np.sum((q[:,0][ok]-target[ok])**2,axis=1))))
    report[key]=dict(stable=int(ok.sum()),before_rms=e0,after_rms=e1,accepted=e1<e0*.99)
    img=cv2.hconcat([cv2.cvtColor(a,cv2.COLOR_GRAY2BGR),cv2.cvtColor(b,cv2.COLOR_GRAY2BGR)])
    cv2.imwrite(str(out.parent/(key+"_compare.png")),img)
out.write_text(json.dumps(dict(views=report,scope="tracked coarse 2D landmarks, not identity or fine-art acceptance",release_allowed=False),indent=2))
if not all(x["accepted"] for x in report.values()):raise RuntimeError("two-view image feedback gate failed")

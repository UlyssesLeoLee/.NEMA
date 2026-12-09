"""Compare independently rendered images; never claim image difference is artistic similarity."""
import hashlib,json
from pathlib import Path
import cv2,numpy as np
p=Path("evidence")
a=json.loads((p/"baseline/native_audit.json").read_text());b=json.loads((p/"candidate/native_audit.json").read_text())
v=json.loads((p/"candidate_validation.json").read_text())
assert a["source_sha256"]==v["source_sha256"] and b["source_sha256"]==v["candidate_sha256"]
assert a["engine"]==b["engine"]=="CYCLES" and a["blender"]==b["blender"]=="4.5.3"
assert a["status"]==b["status"]=="RENDER_COMPLETE_NOT_ART_APPROVED"
required={"portrait_000.png","portrait_045.png","portrait_090.png","portrait_180.png","full_000.png","full_045.png","full_090.png","full_180.png","neutral_face_000.png","wrist_right.png","axilla_left.png"}
aa={r["file"]:r for r in a["renders"]};bb={r["file"]:r for r in b["renders"]}
assert set(aa)==set(bb)==required
records=[];tiles=[]
for name in sorted(required):
    pa=p/"baseline"/name;pb=p/"candidate"/name
    for file,meta in [(pa,aa[name]),(pb,bb[name])]:
        with file.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==meta["sha256"]
    x=cv2.imread(str(pa),cv2.IMREAD_COLOR);y=cv2.imread(str(pb),cv2.IMREAD_COLOR)
    assert x is not None and y is not None and x.shape==y.shape
    for k in ("width","height","samples","projection","azimuth","neutral","center","ortho_scale"):
        assert aa[name].get(k)==bb[name].get(k),(name,k)
    for img in [x,y]:
        gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
        assert gray.std()>5 and np.count_nonzero(cv2.Canny(gray,60,160))>100, "Blank/uninformative render"
    records.append({"view":name,"image_changed":aa[name]["sha256"]!=bb[name]["sha256"],"mean_absolute_pixel_difference":float(np.mean(cv2.absdiff(x,y))),"width":x.shape[1],"height":x.shape[0]})
    if name in ("portrait_000.png","full_000.png","full_090.png","full_180.png"):
        pair=[]
        for img,label in [(x,"V807 baseline"),(y,"V808 candidate")]:
            w=int(img.shape[1]*720/img.shape[0]);im=cv2.resize(img,(w,720),interpolation=cv2.INTER_AREA)
            cv2.putText(im,label,(12,30),cv2.FONT_HERSHEY_SIMPLEX,.6,(245,245,245),1,cv2.LINE_AA);pair.append(im)
        cv2.imwrite(str(p/("comparison_"+name)),np.hstack(pair))
assert any(r["image_changed"] for r in records)
(p/"comparison.json").write_text(json.dumps({"status":"NATIVE_DIAGNOSTIC_COMPARISON_COMPLETE","views":records,"artistic_similarity_score":None,"approved_reference_verified":False,"dynamic_collision_certified":False,"release_allowed":False},indent=2))

import json,struct,hashlib,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.optimize import least_squares
src,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
cfg=json.loads(Path("ariadne/labs/v806/contract.json").read_text())
with src.open("rb") as f:
    digest=hashlib.file_digest(f,"sha256").hexdigest()
assert digest==cfg["source"]["sha256"],"Source hash mismatch"
with src.open("rb") as f:
    magic,ver,total=struct.unpack("<4sII",f.read(12))
    assert (magic,ver,total)==(b"glTF",2,src.stat().st_size)
    size,tag=struct.unpack("<I4s",f.read(8));assert tag==b"JSON"
    d=json.loads(f.read(size));size,tag=struct.unpack("<I4s",f.read(8));assert tag==bytes((66,73,78,0))
    offset=f.tell()
def acc(i):
    a=d["accessors"][i];v=d["bufferViews"][a["bufferView"]]
    typ={5126:"<f4",5125:"<u4",5123:"<u2",5122:"<i2",5121:"u1",5120:"i1"}[a["componentType"]]
    c={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]];item=np.dtype(typ).itemsize
    start=offset+v.get("byteOffset",0)+a.get("byteOffset",0)
    stride=v.get("byteStride",c*item)
    with src.open("rb") as f:
        f.seek(start);b=f.read((a["count"]-1)*stride+c*item)
    return np.ndarray((a["count"],c),dtype=typ,buffer=b,strides=(stride,item)).copy()
names={n.get("name"):i for i,n in enumerate(d["nodes"])}
parent={ch:i for i,n in enumerate(d["nodes"]) for ch in n.get("children",[])}
skin=d["skins"][0]
bind={j:np.linalg.inv(m.reshape(4,4,order="F")) for j,m in zip(skin["joints"],acc(skin["inverseBindMatrices"]))}
chain=[names[n] for n in ("upperarm01.R","upperarm02.R","lowerarm01.R","lowerarm02.R","wrist.R")]
rest={i:R.from_matrix((np.linalg.inv(bind[parent[i]])@bind[i])[:3,:3]) for i in chain}
tr=[np.array(d["nodes"][i]["translation"]) for i in chain]
def fk(rs):
    q=R.identity();pos=np.zeros(3);pts=[]
    for t,r in zip(tr,rs):
        pos=pos+q.apply(t);q=q*r;pts.append(pos.copy())
    return np.array(pts),q
def twist(q):
    v=q.as_quat();ang=np.degrees(2*np.arctan2(v[1],v[3]))
    return float((ang+180)%360-180)
lo=np.array([-85,-100,-80,-12,-70,-12,-145,-12,-8,-85,-65,-28.])
hi=np.array([85,100,80,12,70,12,0,12,8,85,65,28.])
def rots(x):
    return [rest[chain[0]]*R.from_euler("XYZ",x[:3],degrees=True),rest[chain[1]]*R.from_euler("XYZ",x[3:6],degrees=True),rest[chain[2]]*R.from_euler("XYZ",x[6:9],degrees=True),rest[chain[3]]*R.from_euler("Y",x[9],degrees=True),rest[chain[4]]*R.from_rotvec(np.deg2rad([x[10],0,x[11]]))]
def solve(original):
    pt0,q0=fk(original)
    def residual(x):
        pt,q=fk(rots(x))
        return np.r_[(pt[-1]-pt0[-1])*5000,(q0.inv()*q).as_rotvec()*200,(pt[2]-pt0[2])*100,(pt[1]-pt0[1])*30,x[3]*.07,x[4]*.02,x[5]*.07,x[7]*.15,x[8]*.15,x[10]*.04,x[11]*.05]
    trials=[]
    for sign in [-1,1]:
        for init in [0,40,-40]:
            x=np.array([13,init,-5,0,sign*50,0,-72,0,0,sign*75,0,0.])
            trials.append(least_squares(residual,x,bounds=(lo,hi),max_nfev=250))
    best=min(trials,key=lambda x:x.cost);pt,q=fk(rots(best.x))
    return {"wrist_before_twist_deg":twist(rest[chain[-1]].inv()*original[-1]),"wrist_after_twist_deg":twist(rest[chain[-1]].inv()*rots(best.x)[-1]),"wrist_displacement_mm":float(np.linalg.norm(pt[-1]-pt0[-1])*1000),"palm_orientation_error_deg":float(np.rad2deg((q0.inv()*q).magnitude())),"elbow_displacement_mm":float(np.linalg.norm(pt[2]-pt0[2])*1000),"parameters_deg":best.x.tolist()}
original=[R.from_quat(d["nodes"][i]["rotation"]) for i in chain]
static=solve(original)
g=cfg["gates"]
passed=static["wrist_displacement_mm"]<=g["wrist_position_mm"] and static["palm_orientation_error_deg"]<=g["palm_orientation_deg"] and static["elbow_displacement_mm"]<=g["elbow_displacement_mm"]
animation=[]
for a in d.get("animations",[]):
    for ch in a["channels"]:
        i=ch["target"].get("node")
        if i not in chain or ch["target"]["path"]!="rotation":continue
        s=a["samplers"][ch["sampler"]]
        q=acc(s["output"])
        if s.get("interpolation","LINEAR")=="CUBICSPLINE":q=q[1::3]
        vals=[twist(rest[i].inv()*R.from_quat(x)) for x in q]
        animation.append({"bone":d["nodes"][i]["name"],"key_count":len(vals),"relative_y_twist_min_deg":min(vals),"relative_y_twist_max_deg":max(vals)})
report={"source_sha256":digest,"static_constrained_ik_experiment":static,"static_gate_pass":bool(passed),"animation_keyframe_twist_inventory":animation,"all_frame_ik_solved":False,"collision_validated":False,"anatomical_frame_scope":"Original bind local Y used as a diagnostic longitudinal axis; calibrated anatomical axes and coupled forearm twist still required.","model_edited_by_this_solver":False,"release_allowed":False}
(out/"anatomy.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))

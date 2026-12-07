import math
from pathlib import Path
import mitsuba as mi
import drjit as dr
import numpy as np
mi.set_variant("llvm_ad_rgb")
ANGLES=(0,60,120,240,330,30,300)
TRAIN=range(4)
VALID=(4,)
TEST=(5,6)
SIZE=256
SPP=128
SEEDS=(9,17)
def sensor(i):
    a=math.radians(ANGLES[i])
    return mi.load_dict(dict(type="perspective",fov=36,to_world=mi.ScalarTransform4f().look_at(origin=[4.5*math.sin(a),-4.5*math.cos(a),.15],target=[0,0,0],up=[0,0,1]),film=dict(type="hdrfilm",width=SIZE,height=SIZE,pixel_format="rgb",sample_border=True,rfilter=dict(type="box")),sampler=dict(type="independent",sample_count=SPP)))
def scene(path):
    return mi.load_dict({"type":"scene","integrator":{"type":"direct_projective","sppi":0},"emitter":{"type":"constant","radiance":{"type":"rgb","value":[.25,.25,.25]}},"key":{"type":"point","position":[2,-4,4],"intensity":{"type":"rgb","value":[35.,35.,35.]}},"fill":{"type":"point","position":[-3,-2,1],"intensity":{"type":"rgb","value":[12.,12.,12.]}},"shape":{"type":"ply","filename":str(Path(path).resolve()),"bsdf":{"type":"diffuse","reflectance":{"type":"rgb","value":[.32,.25,.19]}}}})
def render(s,i,seed,spp=SPP,params=None):
    return mi.render(s,params,sensor=sensor(i),spp=spp,seed=seed)
def data(s):
    p=mi.traverse(s)
    return np.array(p["shape.vertex_positions"]).reshape(-1,3).copy(), np.array(p["shape.faces"]).reshape(-1,3).astype(int)
def ply(path,v,f):
    with Path(path).open("w") as h:
        h.write(f"ply\nformat ascii 1.0\nelement vertex {len(v)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n")
        for x in v:h.write("%.9g %.9g %.9g\n"%tuple(x))
        for x in f:h.write("3 %d %d %d\n"%tuple(x))
def normal_proxy(v,f):
    t=v[f]; return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])

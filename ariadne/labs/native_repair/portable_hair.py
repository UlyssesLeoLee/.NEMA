"""Repair exact source's skinned tube normals/tangents without Blender re-export.
Run in Blender for quaternion GLB reader; this is portable PBR, not Hair BSDF.
"""
import sys,json,struct,shutil,copy,os
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_hair import GLB,sha,SRC_SHA,unit
src,out=map(lambda x:Path(x).resolve(),sys.argv[sys.argv.index("--")+1:])
assert sha(src)==SRC_SHA;g=GLB(src);d=copy.deepcopy(g.d);out.mkdir(parents=True,exist_ok=True)
tmp=out/"portable_append.bin";base=d["buffers"][0]["byteLength"]
with tmp.open("wb") as f:
    def add(a,typ,ctype=5126,normalized=False):
        a=np.ascontiguousarray(a);f.write(b"\0"*((-f.tell())%4));off=f.tell();f.write(a.tobytes())
        vi=len(d["bufferViews"]);d["bufferViews"].append(dict(buffer=0,byteOffset=base+off,byteLength=a.nbytes,target=34962))
        i=len(d["accessors"]);ac=dict(bufferView=vi,componentType=ctype,count=len(a),type=typ)
        if normalized:ac["normalized"]=True
        d["accessors"].append(ac);return i
    count=0;metrics=[]
    for ni,n,m,a,pp,c,posed,radius in g.bundles():
        fcount,r,_,_=pp.shape
        tang=unit(np.gradient(c,axis=1));rad=pp-c[:,:,None,:]
        normal=unit(rad-(rad*tang[:,:,None,:]).sum(-1,keepdims=True)*tang[:,:,None,:])
        T=unit(np.broadcast_to(tang[:,:,None,:],normal.shape)-normal*(normal*tang[:,:,None,:]).sum(-1,keepdims=True))
        around=np.roll(pp,-1,axis=2)-pp
        handed=np.where((np.cross(normal,T)*around).sum(-1)<0,-1.,1.)
        assert np.isfinite(normal).all() and np.min(np.linalg.norm(normal,axis=-1))>.99
        q=d["meshes"][n["mesh"]]["primitives"][0]["attributes"]
        q["NORMAL"]=add(normal.reshape(-1,3).astype("<f4"),"VEC3")
        q["TANGENT"]=add(np.concatenate([T,handed[:,:,:,None]],axis=-1).reshape(-1,4).astype("<f4"),"VEC4")
        # Subtle neutral per-strand luminance variation; one shared non-metallic material remains.
        rng=np.random.default_rng(814+ni);shade=rng.uniform(.78,1.,fcount)[:,None,None]*(.90+.10*np.linspace(0,1,r))[None,:,None]
        col=np.ones((fcount,r,3,4),np.float32);col[:,:,:,:3]=shade[:,:,:,None]
        q["COLOR_0"]=add(np.rint(col.reshape(-1,4)*255).astype("u1"),"VEC4",5121,True)
        metrics.append({"mesh":m["name"],"strands":fcount,"max_normal_tangent_dot":float(np.max(abs((normal*T).sum(-1))))})
        count+=fcount
assert count==28080 and len(metrics)==114
mid=10;mat=d["materials"][mid];mat["pbrMetallicRoughness"].update(metallicFactor=0.,roughnessFactor=.29)
mat.setdefault("extensions",{})["KHR_materials_anisotropy"]={"anisotropyStrength":.7,"anisotropyRotation":0.}
assert d["skins"]==g.d["skins"] and d["animations"]==g.d["animations"]
d["buffers"][0]["byteLength"]+=tmp.stat().st_size
d["asset"].setdefault("extras",{})["native_repair"]={"scope":"portable static optical attributes, no artistic acceptance","source_sha256":SRC_SHA}
jb=json.dumps(d,separators=(",",":")).encode();jb+=b" "*((-len(jb))%4);bl=d["buffers"][0]["byteLength"];pad=(-bl)%4
dst=out/"portable_groom_NOT_FINAL.glb"
with dst.open("wb") as f,src.open("rb") as s,tmp.open("rb") as a:
    f.write(struct.pack("<4sII",b"glTF",2,28+len(jb)+bl+pad));f.write(struct.pack("<I4s",len(jb),b"JSON"));f.write(jb);f.write(struct.pack("<I4s",bl+pad,b"BIN\0"));s.seek(g.offset);left=base
    while left:
        b=s.read(min(left,8*1024*1024));assert b;f.write(b);left-=len(b)
    shutil.copyfileobj(a,f,8*1024*1024);f.write(b"\0"*pad)
r=GLB(dst)
assert r.d["skins"]==g.d["skins"] and r.d["animations"]==g.d["animations"]
(out/"portable_groom.json").write_text(json.dumps({"source_sha256":SRC_SHA,"candidate_sha256":sha(dst),"strands":count,"metrics":metrics,"geometry_and_animation_preserved":True,"release_allowed":False},indent=2))
tmp.unlink()

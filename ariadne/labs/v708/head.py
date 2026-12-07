import bpy, numpy as np, json, hashlib
from pathlib import Path
p=Path("sculpt-evidence"); p.mkdir(exist_ok=True)
s=Path("source")
verts=[]; faces=[]; group=""
for l in (s/"base.obj").read_text().splitlines():
    a=l.split()
    if not a: continue
    if a[0]=="v": verts.append([float(x) for x in a[1:4]])
    if a[0]=="g": group=a[1]
    if a[0]=="f" and group=="body":
        f=[int(x.split("/")[0])-1 for x in a[1:]]
        faces.extend((f[0],f[i],f[i+1]) for i in range(1,len(f)-1))
v=np.asarray(verts,dtype=np.float64)
def apply(v,path,w):
    for l in path.read_text().splitlines():
        a=l.split()
        if not a or a[0].startswith("#"): continue
        assert len(a)==4
        v[int(a[0])]+=w*np.array([float(x) for x in a[1:]])
apply(v,s/"caucasian-female-young.target",1.)
body=np.unique(np.asarray(faces).ravel())
low,high=v[body,1].min(),v[body,1].max()
cut=high-.18*(high-low)
f=np.asarray([f for f in faces if all(v[i,1]>cut for i in f)])
ids=np.unique(f); remap=np.full(len(v),-1); remap[ids]=np.arange(len(ids)); f=remap[f]
src=v[ids].copy()
# Fixed source-derived normalization and canonical Z-up camera convention.
center=(src.min(axis=0)+src.max(axis=0))/2
scale=max(np.ptp(src,axis=0))/2
def transform(x):
    a=(x-center)/scale
    return a[:,[0,2,1]]*np.array([1,-1,1])
target=v.copy()
# Target only. Inverse script receives its renders, not these morph coefficients.
for name,w in [("chin-width-decr.target",.8),("nose-point-width-decr.target",.65),("mouth-cupidsbow-incr.target",.85),("mouth-angles-up.target",.55)]:
    apply(target,s/name,w)
a=transform(src); b=transform(target[ids])
assert len(a)>1000 and len(f)>1000
def ply(path,vs):
    with path.open("w") as h:
        h.write(f"ply\nformat ascii 1.0\nelement vertex {len(vs)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n")
        for x in vs:h.write("%.9g %.9g %.9g\n"%tuple(x))
        for x in f:h.write("3 %d %d %d\n"%tuple(x))
ply(p/"source.ply",a);ply(p/"target.ply",b)
bpy.ops.wm.read_factory_settings(use_empty=True)
m=bpy.data.meshes.new("AdultHead");m.from_pydata(a.tolist(),[],f.tolist());m.update()
o=bpy.data.objects.new("AdultHead",m);bpy.context.collection.objects.link(o)
bpy.context.view_layer.objects.active=o;o.select_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str((p/"head_source.blend").resolve()))
(p/"native.json").write_text(json.dumps({"scope":"pinned MakeHuman adult head morph fixture, not Ariadne","vertices":len(a),"triangles":len(f),"source_scale":float(scale),"source_ids":ids.tolist(),"blender":bpy.app.version_string,"pose":"static","source_hashes":{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in s.iterdir() if x.is_file()}},indent=2))

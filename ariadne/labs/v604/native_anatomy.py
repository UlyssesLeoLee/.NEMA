# Independent CC0 anatomy fixture. Not the integrated Ariadne character.
import bpy, json, math, hashlib, os, sys
from pathlib import Path
from mathutils import Vector, Quaternion
import numpy as np
root=Path("source"); out=Path("evidence"); out.mkdir(exist_ok=True)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def gitsha(p):
    b=p.read_bytes(); return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
pins={"base.obj":"d26635e9326e3cca30778fd7b9c00062b03cce09","female.target":"9d1f0cbeedc9a6a51abe33f1ebb5fa7c5a7edbf1","default.mhskel":"b02cbecae00143856410d7561adf006d83bf9b3e","default_weights.mhw":"66185806afacf87749be8e5cf6dbf66496b2a6b0","LICENSE.ASSETS.md":"f3ede1fc3318f8d794e2cb51924186c62f02f71a"}
for f,h in pins.items(): assert gitsha(root/f)==h,(f,gitsha(root/f))
v=[]; faces=[]; group=""
for line in (root/"base.obj").read_text().splitlines():
    t=line.split()
    if not t: continue
    if t[0]=="v": v.append(list(map(float,t[1:4])))
    if t[0]=="g": group=t[1]
    if t[0]=="f" and group=="body": faces.append([int(s.split("/")[0])-1 for s in t[1:]])
v=np.array(v,dtype=np.float64); assert len(v)==19158 and len(faces)>10000
d=np.zeros_like(v)
for line in (root/"female.target").read_text().splitlines():
    t=line.split()
    if len(t)==4 and t[0].isdigit(): d[int(t[0])]=list(map(float,t[1:]))
assert np.count_nonzero(d)>10000
v+=d
# MakeHuman decimeters, Y-up, forward Z -> Blender meters, Z-up, forward -Y.
v=v[:,[0,2,1]]*.1; v[:,1]*=-1
ids=sorted(set(i for f in faces for i in f)); remap={i:j for j,i in enumerate(ids)}
v[:,2]-=v[ids,2].min()
spec=json.loads((root/"default.mhskel").read_text()); weights=json.loads((root/"default_weights.mhw").read_text())
assert spec["license"]=="CC0" and weights["license"]=="CC0"
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh=bpy.data.meshes.new("Independent_HM08_body_quads")
mesh.from_pydata(v[ids].tolist(),[],[[remap[i] for i in f] for f in faces]);mesh.update()
body=bpy.data.objects.new("CC0_Adult_Anatomy_Lab",mesh);bpy.context.collection.objects.link(body)
for p in mesh.polygons:p.use_smooth=True
mat=bpy.data.materials.new("Neutral_clay");mat.diffuse_color=(.58,.52,.45,1);body.data.materials.append(mat)
ad=bpy.data.armatures.new("Fresh_source_landmark_rig")
rig=bpy.data.objects.new("Fresh_source_landmark_rig",ad);bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
j={k:Vector(v[indices].mean(0)) for k,indices in spec["joints"].items()}
for name,s in spec["bones"].items():
    b=ad.edit_bones.new(name); b.head=j[s["head"]]; b.tail=j[s["tail"]]
    if b.length<1e-5: b.tail=b.head+Vector((0,0,.001))
    plane=spec.get("planes",{}).get(s.get("rotation_plane"))
    if plane and len(plane)==3 and all(k in j for k in plane):
        normal=(j[plane[1]]-j[plane[0]]).cross(j[plane[2]]-j[plane[0]])
        if normal.length>1e-6: b.align_roll(normal.normalized())
for name,s in spec["bones"].items():
    if s.get("parent"): ad.edit_bones[name].parent=ad.edit_bones[s["parent"]]
bpy.ops.object.mode_set(mode="OBJECT")
# Independent source weights are a baseline, not an optimized BBW result.
names=list(spec["bones"]); lookup={n:k for k,n in enumerate(names)}
W=np.zeros((len(ids),len(names)))
for n,entries in weights["weights"].items():
    if n in lookup:
        for i,w in entries:
            if i in remap: W[remap[i],lookup[n]]+=w
assert np.min(W)>=0
s=W.sum(1); assert (s>0).all(),int((s==0).sum())
W/=s[:,None]
# Export-compatible top-four baseline; preserve source topology and source weights separately in manifest.
top=np.argsort(W,axis=1)[:,-4:]; wt=np.take_along_axis(W,top,axis=1)
discard=1-wt.sum(1); wt/=wt.sum(1)[:,None]
for n in names: body.vertex_groups.new(name=n)
for i in range(len(ids)):
    for k,w in zip(top[i],wt[i]):
        if w>0:body.vertex_groups[int(k)].add([i],float(w),"REPLACE")
body.parent=rig
mod=body.modifiers.new("Armature_DQS_reference","ARMATURE"); mod.object=rig;mod.use_deform_preserve_volume=True
# An editable multiresolution authoring branch. Not a manual artistic sculpt.
bpy.ops.object.select_all(action="DESELECT");body.select_set(True);bpy.context.view_layer.objects.active=body
multi=body.modifiers.new("Native_multires_authoring","MULTIRES")
bpy.ops.object.modifier_move_up(modifier=multi.name)
bpy.ops.object.multires_subdivide(modifier=multi.name,mode="CATMULL_CLARK")
multi.levels=1;multi.sculpt_levels=1;multi.render_levels=1
body["lab_only"]=True;body["source_commit"]="a8bc2d54ff0ac92e78ff71431b1023eda42bf482"
body["source_weights_not_BBW"]=True
bpy.context.scene.frame_start=1;bpy.context.scene.frame_end=121
# Flex toward anterior in each arm's neutral local frame. Diagnostic not an OpenSim-certified axis.
axes={}
for side in ["L","R"]:
    p=rig.pose.bones["lowerarm01."+side]
    direction=(p.bone.tail_local-p.bone.head_local).normalized()
    anterior=Vector((0,-1,0)); axis=direction.cross(anterior).normalized()
    local=p.bone.matrix_local.to_3x3().inverted()@axis
    axes[side]=list(local)
    p.rotation_mode="QUATERNION"
    for frame,angle in [(1,0),(31,45),(61,90),(91,135),(121,0)]:
        p.rotation_quaternion=Quaternion(local,math.radians(angle))
        p.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=p.name)
rig.animation_data.action.name="Independent_bilateral_flexion_probe"
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str((out/"V604_Independent_Anatomy.blend").resolve()))
# Disable multires for GLB export to retain original independent quad-derived topology;
# turn off preserve-volume because GLB uses LBS. Explicitly test native DQS versus LBS.
multi.show_viewport=False;multi.show_render=False
def evaluated():
    bpy.context.view_layer.update(); obj=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=obj.to_mesh(); arr=np.array([tuple(x.co) for x in m.vertices]);obj.to_mesh_clear();return arr
scene=bpy.context.scene; scene.frame_set(1);rest=evaluated()
edges=np.array([tuple(e.vertices) for e in mesh.edges])
base=np.linalg.norm(rest[edges[:,0]]-rest[edges[:,1]],axis=1)
valid=base>1e-7
samples=[]
for preserve in [False,True]:
    mod.use_deform_preserve_volume=preserve
    for frame in [1,16,31,46,61,76,91,106,121]:
        scene.frame_set(frame); a=evaluated()
        strain=np.abs(np.log(np.maximum(np.linalg.norm(a[edges[:,0]]-a[edges[:,1]],axis=1)[valid],1e-10)/base[valid]))
        samples.append({"mode":"DQS" if preserve else "LBS","frame":frame,"finite":bool(np.isfinite(a).all()),"whole_body_edge_log_strain_p99":float(np.quantile(strain,.99))})
mod.use_deform_preserve_volume=False;scene.frame_set(1)
bpy.ops.object.select_all(action="DESELECT");body.select_set(True);rig.select_set(True)
bpy.context.view_layer.objects.active=body
bpy.ops.export_scene.gltf(filepath=str((out/"V604_Independent_Anatomy_Lab.glb").resolve()),export_format="GLB",use_selection=True,export_animations=True,export_skins=True,export_apply=False)
p=out/"V604_Independent_Anatomy_Lab.glb"
import struct
with p.open("rb") as f:
    magic,version,total=struct.unpack("<III",f.read(12));n,t=struct.unpack("<II",f.read(8));g=json.loads(f.read(n))
assert magic==0x46546c67 and total==p.stat().st_size and g.get("skins") and g.get("animations")
audit={"status":"INDEPENDENT_ASSET_LAB_ONLY","release_allowed":False,"formal_react_credit":0,"source_sha256":{f:sha(root/f) for f in pins},"body_vertices":len(ids),"body_faces":len(faces),"quad_faces":sum(len(f)==4 for f in faces),"new_rig_bones":len(names),"max_discarded_weight":float(discard.max()),"unweighted_vertices":int((s==0).sum()),"max_normalization_error":float(np.max(abs(wt.sum(1)-1))),"multires_levels":1,"diagnostic_axes":axes,"samples":samples,"glb_sha256":sha(p),"glb_joints":len(g["skins"][0]["joints"]),"glb_animations":len(g["animations"]),"limitations":["Adult macro target plus source mesh, not artist-approved new Ariadne sculpt.","Source weights baseline; no BBW or OpenSim anatomical axis validation.","Native DQS evaluated in Blender; GLB LBS only.","No old V603 data, garment, hair, or face identity integration.","No collision or formal art pass."]}
(out/"V604_Audit.json").write_text(json.dumps(audit,indent=2));print("V604_AUDIT",json.dumps(audit),flush=True)
# Same-camera upper-arm comparison via CPU Cycles. Fail independently of model export.
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8;scene.render.resolution_x=640;scene.render.resolution_y=480;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new("Lab_world");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.3,.3,.3,1);scene.world.node_tree.nodes["Background"].inputs[1].default_value=.6
for loc,energy in [((2,-3,3),350),((-2,-1,2),250),((0,2,3),300)]:
    bpy.ops.object.light_add(type="AREA",location=loc);light=bpy.context.object;light.data.energy=energy;light.data.shape="DISK";light.data.size=3;light.rotation_euler=(Vector((0,0,1.25))-light.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add();camera=bpy.context.object;scene.camera=camera;camera.data.type="ORTHO";camera.data.ortho_scale=1.85
center=Vector((0,0,1.30))
for frame in [1,61,91]:
    scene.frame_set(frame)
    for deg in [0,135,225]:
        a=math.radians(deg);camera.location=center+Vector((3*math.sin(a),-3*math.cos(a),.12));camera.rotation_euler=(center-camera.location).to_track_quat("-Z","Y").to_euler()
        scene.render.filepath=str((out/f"V604_LBS_f{frame}_az{deg}.png").resolve());bpy.ops.render.render(write_still=True)

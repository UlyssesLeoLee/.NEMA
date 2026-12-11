"""V868 native wrist correction. Requires exact artist-approved reference frame and bone names."""
import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector, Quaternion
from math import radians, degrees
OUT=Path("evidence");OUT.mkdir(exist_ok=True)
cfg=json.loads(sys.argv[sys.argv.index("--")+1])
s=bpy.context.scene
def report(data): (OUT/"wrist_report.json").write_text(json.dumps(data,indent=2))
def evaluate(f):
    s.frame_set(f);bpy.context.view_layer.update()
def quat(b):
    return b.rotation_quaternion.copy() if b.rotation_mode=="QUATERNION" else b.rotation_euler.to_quaternion()
def correction(q,r,limit):
    d=r.inverted()@q
    if d.w<0: d.negate()
    twist=Quaternion((d.w,0,d.y,0))
    if twist.magnitude<1e-8: raise RuntimeError("ambiguous swing")
    twist.normalize()
    swing=d@twist.inverted()
    if swing.angle>radians(limit): swing=Quaternion().slerp(swing,radians(limit)/swing.angle)
    return (r@swing).normalized()
def inventory():
    return [{"name":o.name,"pose_position":o.data.pose_position,"action":o.animation_data.action.name if o.animation_data and o.animation_data.action else None,"bones":[{"name":b.name,"parent":b.parent.name if b.parent else None} for b in o.pose.bones]} for o in s.objects if o.type=="ARMATURE"]
report({"status":"SOURCE_INSPECTED","rigs":inventory(),"orb_candidates":[o.name for o in s.objects if any(x in o.name.lower() for x in ("orb","sphere","gold ball","golden ball"))],"art_approved":False})
if not all(cfg.get(k) not in (None,"") for k in ("armature","wrist","orb","reference_frame")): raise RuntimeError("Verified bone, orb and approved pose frame required; inspect wrist_report.json")
rig=bpy.data.objects[cfg["armature"]];orb=bpy.data.objects[cfg["orb"]]
bones=[rig.pose.bones[x] for x in [cfg.get("forearm"),cfg["wrist"]] if x]
wrist=bones[-1];ad=rig.animation_data
assert rig.type=="ARMATURE" and rig.data.pose_position=="POSE" and ad and ad.action,"active posed action required"
assert len(bones)==1 or wrist.parent==bones[0],"explicit forearm must be direct parent"
assert not any(not t.mute and any(not st.mute for st in t.strips) for t in ad.nla_tracks),"active NLA requires isolation"
assert all(not any(not c.mute and c.influence>0 for c in b.constraints) and b.rotation_mode!="AXIS_ANGLE" for b in bones),"constraint/axis-angle not supported"
old=ad.action
first,last=math.floor(old.frame_range[0]),math.ceil(old.frame_range[1]);ref=int(cfg["reference_frame"]);assert first<=ref<=last and last-first<=3000
paths={b.path_from_id("rotation_quaternion" if b.rotation_mode=="QUATERNION" else "rotation_euler") for b in bones}
assert not any(f.data_path in paths for f in ad.drivers)
def points(): return (rig.matrix_world@wrist.head,rig.matrix_world@wrist.tail,orb.matrix_world.translation.copy())
evaluate(ref);refs=[quat(b) for b in bones];p=points();contact=p[2]-p[1]
frames={};base={};scores={}
for f in range(first,last+1):
    evaluate(f);frames[f]=[quat(b) for b in bones];base[f]=points()
    scores[f]=max(min((r.inverted()@q).angle,2*math.pi-(r.inverted()@q).angle) for r,q in zip(refs,frames[f]))
worst=max(scores,key=scores.get)
# Camera positions frozen at baseline worst frame; do not move between renders.
evaluate(worst)
body=next((o for o in s.objects if o.type=="MESH" and "independent adult anatomy" in o.name.lower() and not o.hide_render),None)
assert body,"visible full-body anatomy required"
bb=[body.matrix_world@Vector(c) for c in body.bound_box]
center=sum(bb,Vector())/len(bb);height=max(p.z for p in bb)-min(p.z for p in bb)
hand=(base[worst][0]+base[worst][2])/2
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=True
s.render.image_settings.file_format="PNG";s.render.resolution_percentage=100
s.world=bpy.data.worlds.new("V868 neutral world");s.world.use_nodes=True;s.world.node_tree.nodes["Background"].inputs[0].default_value=(.22,.22,.22,1);s.world.node_tree.nodes["Background"].inputs[1].default_value=.4
for o in s.objects:
    if o.type=="LIGHT":o.hide_render=True
for name,offset,energy,size in [("Key",(-1,-2,2),450,1.5),("Fill",(1,-1,1),200,1.5),("Rim",(1,1,1.5),300,1.2)]:
    d=bpy.data.lights.new("V868 "+name,"AREA");d.energy=energy;d.size=size
    o=bpy.data.objects.new(d.name,d);s.collection.objects.link(o);o.location=center+Vector(offset);o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
cam_data=bpy.data.cameras.new("V868 fixed camera");cam=bpy.data.objects.new(cam_data.name,cam_data);s.collection.objects.link(cam);cam_data.type="ORTHO";s.camera=cam
views=[("full",center,Vector((0,-4,0)),max(height*1.25,2.2),900,1100),("wrist_front",hand,Vector((0,-3,0)),.36,900,900),("wrist_side",hand,Vector((3,0,0)),.36,900,900)]
def render(prefix):
    evaluate(worst)
    for name,target,offset,scale,x,y in views:
        cam.location=target+offset;cam.rotation_euler=(-offset).to_track_quat("-Z","Y").to_euler();cam_data.ortho_scale=scale
        s.render.resolution_x=x;s.render.resolution_y=y;s.render.filepath=str((OUT/(prefix+"_"+name+".png")).resolve());bpy.ops.render.render(write_still=True)
render("before")
slot_id=ad.action_slot.identifier if ad.action_slot else None
candidate=old.copy();candidate.name=old.name+"_V868";ad.action=candidate
if slot_id: ad.action_slot=next(x for x in candidate.slots if x.identifier==slot_id)
if candidate.is_action_layered:
    bags=[st.channelbag(ad.action_slot,ensure=False) for l in candidate.layers for st in l.strips if st.type=="KEYFRAME"]
    bags=[b for b in bags if b];assert len(bags)==1,"complex layered action"
    curves=bags[0].fcurves
else:curves=candidate.fcurves
for fc in list(curves):
    if fc.data_path in paths:curves.remove(fc)
prev=[None]*len(bones);eu=[None]*len(bones)
for f in range(first,last+1):
    evaluate(f)
    for i,b in enumerate(bones):
        q=correction(frames[f][i],refs[i],12 if b==wrist else 180)
        if prev[i] is not None and prev[i].dot(q)<0:q.negate()
        prev[i]=q.copy()
        if b.rotation_mode=="QUATERNION":b.rotation_quaternion=q;prop="rotation_quaternion"
        else:
            e=q.to_euler(b.rotation_mode,eu[i]) if eu[i] is not None else q.to_euler(b.rotation_mode)
            b.rotation_euler=e;eu[i]=e.copy();prop="rotation_euler"
        assert b.keyframe_insert(data_path=prop,frame=f,group=b.name)
for fc in curves:
    if fc.data_path in paths:
        for k in fc.keyframe_points:k.interpolation="LINEAR"
pivot=orb_drift=contact_drift=0;scale=s.unit_settings.scale_length*1000
for f in range(first,last+1):
    evaluate(f);h,t,o=points();h0,t0,o0=base[f]
    pivot=max(pivot,(h-h0).length*scale);orb_drift=max(orb_drift,(o-o0).length*scale);contact_drift=max(contact_drift,((o-t)-contact).length*scale)
passed=pivot<=3 and orb_drift<=.1 and contact_drift<=3
report({"status":"CANDIDATE" if passed else "REJECTED","frames":[first,last],"reference_frame":ref,"worst_frame":worst,"max_pivot_mm":pivot,"max_orb_drift_mm":orb_drift,"max_contact_proxy_mm":contact_drift,"contact_scope":"wrist tail to orb center proxy; not surface contact certification","art_approved":False})
if not passed:raise RuntimeError("wrist pivot/contact gate failed")
render("after")
# Diagnostic only: no production scene or GLB overwrite. Full-body motion and surface-contact gates still required.

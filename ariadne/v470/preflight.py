import bpy, json, os, hashlib, pathlib, math
from mathutils import Vector
out=pathlib.Path("v470-output"); out.mkdir(exist_ok=True)
src=pathlib.Path("input/source.glb")
report={"version":"V470","blender":bpy.app.version_string,"release_allowed":False,"formal_react_credit":0,"source_present":src.exists(),"checks":{}}
def save():
    (out/"preflight.json").write_text(json.dumps(report,indent=2))
save()
if not src.exists():
    report["blocker"]="Full source GLB not supplied through authorized private handoff"
    save()
    raise SystemExit(0)
report["source_sha256"]=hashlib.sha256(src.read_bytes()).hexdigest()
expected=os.environ.get("SOURCE_SHA256","")
if not expected or report["source_sha256"]!=expected:
    report["blocker"]="Source hash absent or mismatched"; save(); raise SystemExit(0)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src.resolve()))
armatures=[o for o in bpy.data.objects if o.type=="ARMATURE"]
meshes=[o for o in bpy.data.objects if o.type=="MESH"]
report["checks"]["armatures"]=[{"name":a.name,"bones":len(a.data.bones)} for a in armatures]
report["checks"]["meshes"]=[{"name":o.name,"vertices":len(o.data.vertices),"polygons":len(o.data.polygons),"armature_modifiers":sum(m.type=="ARMATURE" for m in o.modifiers)} for o in meshes]
report["checks"]["bone_lengths"]=[{"armature":a.name,"name":b.name,"parent":b.parent.name if b.parent else None,"head_world":list(a.matrix_world@b.head_local),"tail_world":list(a.matrix_world@b.tail_local),"length_world":(a.matrix_world@b.tail_local-a.matrix_world@b.head_local).length} for a in armatures for b in a.data.bones]
report["checks"]["weight_errors"]=[{"name":o.name,"unweighted":sum(not v.groups for v in o.data.vertices),"max_sum_error":max((abs(sum(g.weight for g in v.groups)-1) for v in o.data.vertices),default=0)} for o in meshes if any(m.type=="ARMATURE" for m in o.modifiers)]
report["checks"]["cloth_solver_available"]=hasattr(bpy.types,"ClothModifier")
report["checks"]["hair_curves_available"]=hasattr(bpy.types,"Curves")
bpy.ops.wm.save_as_mainfile(filepath=str((out/"source_readback.blend").resolve()))
report["checks"]["blend_readback_created"]=True
report["blocker"]="Independent approved camera-matched targets and asset provenance still required; no formal credit."
save()

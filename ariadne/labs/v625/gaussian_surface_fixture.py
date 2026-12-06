import bpy, json, pathlib, math, struct, hashlib
from mathutils import Vector
out=pathlib.Path("evidence");out.mkdir(exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
# Synthetic fixture; no private character data. A deformable triangle with UV Gaussian texture.
mesh=bpy.data.meshes.new("Surface binding fixture");mesh.from_pydata([(0,0,0),(1,0,0),(0,1,0)],[],[(0,1,2)]);mesh.update()
ob=bpy.data.objects.new("Gaussian surface fixture",mesh);bpy.context.collection.objects.link(ob)
uv=mesh.uv_layers.new(name="GaussianUV")
for i,p in enumerate([(0,0),(1,0),(0,1)]):uv.data[i].uv=p
img=bpy.data.images.new("Anisotropic Gaussian bake",width=128,height=128,alpha=True)
pix=[]
for y in range(128):
 for x in range(128):
  u=(x+.5)/128;v=(y+.5)/128
  a=math.exp(-.5*(((u-.28)/.07)**2+((v-.33)/.13)**2))
  pix.extend([.1+.7*a,.12+.42*a,.17+.06*a,1])
img.pixels.foreach_set(pix);img.filepath_raw=str(out/"Gaussian_fixture.png");img.file_format="PNG";img.save();img.pack()
mat=bpy.data.materials.new("Gaussian baked fallback");mat.use_nodes=True
tex=mat.node_tree.nodes.new("ShaderNodeTexImage");tex.image=img;mat.node_tree.links.new(tex.outputs["Color"],mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"]);mesh.materials.append(mat)
ob.shape_key_add(name="Basis");key=ob.shape_key_add(name="Surface deformation");key.data[2].co.z=.3
key.value=0;key.keyframe_insert("value",frame=1);key.value=1;key.keyframe_insert("value",frame=31);key.value=0;key.keyframe_insert("value",frame=61)
bpy.context.scene.frame_set(1);bpy.context.scene.frame_end=61
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Gaussian_Surface_Fixture.blend"))
p=out/"Gaussian_Surface_Fixture.glb";bpy.ops.export_scene.gltf(filepath=str(p),export_format="GLB",export_animations=True)
raw=p.read_bytes();ln,typ=struct.unpack_from("<II",raw,12);j=json.loads(raw[20:20+ln]);assert j.get("animations") and j.get("textures") and j["meshes"][0]["primitives"][0].get("targets")
# Surface anchor evaluated from actual native deformed mesh.
centers=[]
for f in [1,16,31,46,61]:
 bpy.context.scene.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();m=ob.evaluated_get(dg).to_mesh();c=sum((m.vertices[i].co*w for i,w in enumerate([.39,.28,.33])),Vector());centers.append({"frame":f,"center":list(c)});ob.evaluated_get(dg).to_mesh_clear()
assert abs(centers[2]["center"][2]-.099)<1e-5
report={"status":"NATIVE_BLENDER_SYNTHETIC_SURFACE_BINDING_TEST_PASS","blender_version":bpy.app.version_string,"glb_sha256":hashlib.sha256(raw).hexdigest(),"animation_count":len(j["animations"]),"texture_count":len(j["textures"]),"surface_anchor_samples":centers,"limitations":["Synthetic fixture, not Ariadne.","Analytic Gaussian texture, not trained Gaussian Splatting.","No physical cloth or collision validation."],"release_allowed":False}
(out/"Audit.json").write_text(json.dumps(report,indent=2));print("V625_NATIVE",json.dumps(report))

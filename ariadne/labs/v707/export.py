import bpy,json
from pathlib import Path
p=Path("sculpt-evidence")
with (p/"optimized.ply").open() as h:
    nv=nf=0
    for line in h:
        if line.startswith("element vertex "): nv=int(line.split()[-1])
        if line.startswith("element face "): nf=int(line.split()[-1])
        if line.strip()=="end_header": break
    v=[tuple(map(float,h.readline().split())) for _ in range(nv)]
    f=[tuple(map(int,h.readline().split()[1:])) for _ in range(nf)]
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh=bpy.data.meshes.new("InverseFixture");mesh.from_pydata(v,[],f);mesh.update()
o=bpy.data.objects.new("InverseFixture",mesh);bpy.context.collection.objects.link(o)
bpy.context.view_layer.objects.active=o;o.select_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str((p/"optimized_fixture.blend").resolve()))
bpy.ops.export_scene.gltf(filepath=str((p/"optimized_fixture.glb").resolve()),export_format="GLB")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str((p/"optimized_fixture.glb").resolve()))
assert sum(len(x.data.polygons) for x in bpy.context.scene.objects if x.type=="MESH")==nf
(p/"readback.json").write_text(json.dumps({"triangles":nf,"scope":"synthetic fixture","release_allowed":False}))

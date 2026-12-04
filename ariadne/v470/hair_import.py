import bpy, pathlib, json, hashlib
out=pathlib.Path("v470-output")
out.mkdir(exist_ok=True)
report={"release_allowed":False,"formal_react_credit":0,"assets":[]}
for name in ("long01","braid01"):
    files=list(pathlib.Path("recovered/hair").rglob(name+".obj"))
    if len(files)!=1:
        report["assets"].append({"name":name,"status":"missing_or_ambiguous"}); continue
    p=files[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=str(p.resolve()))
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    texture=p.with_name(name+"_diffuse.png")
    for o in objects:
        if texture.exists():
            mat=bpy.data.materials.new(name+"_source_diffuse")
            mat.use_nodes=True
            nodes=mat.node_tree.nodes
            tex=nodes.new("ShaderNodeTexImage")
            tex.image=bpy.data.images.load(str(texture.resolve()))
            bs=nodes.get("Principled BSDF")
            mat.node_tree.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
            o.data.materials.clear()
            o.data.materials.append(mat)
    bpy.ops.file.pack_all()
    dest=out/(name+"_source_import.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(dest.resolve()))
    report["assets"].append({"name":name,"source_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"status":"imported","meshes":[{"name":o.name,"vertices":len(o.data.vertices),"faces":len(o.data.polygons),"uv_layers":len(o.data.uv_layers)} for o in objects],"texture_present":texture.exists(),"mhclo_present":p.with_suffix(".mhclo").exists(),"blend_sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),"scalp_registration":"not_executed"})
(out/"hair_import.json").write_text(json.dumps(report,indent=2))
print("HAIR_IMPORT_REPORT",json.dumps(report))
if any(a["status"]!="imported" or not a["meshes"] or not all(m["uv_layers"] for m in a["meshes"]) for a in report["assets"]):
    raise RuntimeError("Hair import geometry or UV gate failed")

"""Native Hair Curves and portable glTF optical attributes. No synthetic full character."""
import bpy,sys,math,json,struct,hashlib,os
from pathlib import Path
import numpy as np
from mathutils import Vector,Quaternion
SRC_SHA="6b0cc3ed76f96f2104233ede6bd08a15b265b1ee56bae8b7e7414fe503aac090"
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
def hair_material():
    m=bpy.data.materials.new("Ariadne | Cycles melanin gold-blonde")
    m.use_nodes=True;n=m.node_tree.nodes;n.clear()
    h=n.new("ShaderNodeBsdfHairPrincipled");h.parametrization="MELANIN"
    h.inputs["Melanin"].default_value=.29
    h.inputs["Melanin Redness"].default_value=.27
    h.inputs["Roughness"].default_value=.32
    if "Radial Roughness" in h.inputs:h.inputs["Radial Roughness"].default_value=.29
    if "Random Color" in h.inputs:h.inputs["Random Color"].default_value=.22
    o=n.new("ShaderNodeOutputMaterial");m.node_tree.links.new(h.outputs[0],o.inputs["Surface"])
    return m
def make_curves(name,points,radii,mat):
    f,r,_=points.shape
    cu=bpy.data.hair_curves.new(name);cu.add_curves([r]*f)
    cu.attributes["position"].data.foreach_set("vector",np.asarray(points,dtype=np.float32).ravel())
    radius=cu.attributes.get("radius") or cu.attributes.new("radius","FLOAT","POINT")
    radius.data.foreach_set("value",np.asarray(radii,dtype=np.float32).ravel())
    cu.materials.append(mat)
    ob=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(ob)
    # Geometry Nodes consumes the explicit point-domain radius. Hair BSDF remains native.
    group=bpy.data.node_groups.new(name+" | radius and material","GeometryNodeTree")
    group.interface.new_socket(name="Geometry",in_out="INPUT",socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    n=group.nodes;link=group.links
    inp=n.new("NodeGroupInput");out=n.new("NodeGroupOutput")
    attr=n.new("GeometryNodeInputNamedAttribute");attr.data_type="FLOAT";attr.inputs["Name"].default_value="radius"
    rad=n.new("GeometryNodeSetCurveRadius");sm=n.new("GeometryNodeSetMaterial");sm.inputs["Material"].default_value=mat
    link.new(inp.outputs["Geometry"],rad.inputs["Curve"]);link.new(attr.outputs["Attribute"],rad.inputs["Radius"])
    link.new(rad.outputs["Curve"],sm.inputs["Geometry"]);link.new(sm.outputs["Geometry"],out.inputs["Geometry"])
    mod=ob.modifiers.new("Groom optical radius","NODES");mod.node_group=group
    return ob
def light(name,loc,power,size,target):
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.shape="DISK";d.size=size
    ob=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(ob);ob.location=loc
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
def render(out,center,span,az=0,res=(800,800),samples=96):
    for o in list(bpy.context.scene.objects):
        if o.name.startswith("NR optical "):bpy.data.objects.remove(o,do_unlink=True)
    s=bpy.context.scene;s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=samples;s.cycles.use_denoising=False;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.01
    s.render.resolution_x,s.render.resolution_y=res;s.render.resolution_percentage=100
    s.world=bpy.data.worlds.new("Neutral world");s.world.use_nodes=True;s.world.node_tree.nodes["Background"].inputs[1].default_value=.25
    s.view_settings.view_transform="AgX";s.view_settings.exposure=-.45
    camd=bpy.data.cameras.new("NR optical camera");cam=bpy.data.objects.new("NR optical camera",camd);bpy.context.collection.objects.link(cam)
    c=Vector(center);a=math.radians(az);cam.location=c+Vector((2*math.sin(a),-2*math.cos(a),0));cam.rotation_euler=(c-cam.location).to_track_quat("-Z","Y").to_euler();camd.type="ORTHO";camd.ortho_scale=span;s.camera=cam
    for n,o,p,z in [("Key",(-.7,-.8,.6),65,.55),("Rim",(.6,.5,.45),80,.45),("Fill",(.6,-.5,.1),25,.6)]:
        light("NR optical "+n,c+Vector(o),p*.65,z,c)
    s.render.image_settings.file_format="PNG";s.render.filepath=str(out);bpy.ops.render.render(write_still=True)
    assert Path(out).stat().st_size>1000
def probe(out):
    # Independent curl fixture; the point path is derived from selected V812 sampled guide coordinates.
    g=np.array(json.loads(Path(__file__).with_name("guide_probe.json").read_text()),float)
    t=np.linspace(0,1,96);mat=hair_material();count=0
    for k,q in enumerate(g):
        x=np.linspace(0,1,len(q));p=np.stack([np.interp(t,x,q[:,c]) for c in range(3)],axis=1)
        # Smooth interpolation without changing the stored probe input.
        for _ in range(3):p[1:-1]=.15*p[:-2]+.70*p[1:-1]+.15*p[2:]
        tangent=unit(np.gradient(p,axis=0));u=unit(np.cross(tangent,[0,0,1]));v=unit(np.cross(tangent,u))
        f=180;a=np.arange(f)*2.399963229728653;r=np.sqrt((np.arange(f)+.5)/f)*.009
        envelope=(.2+.8*np.clip(t/.2,0,1))*(1-.9*np.clip((t-.85)/.15,0,1))
        pts=p[None,:,:]+r[:,None,None]*envelope[None,:,None]*(np.cos(a)[:,None,None]*u+np.sin(a)[:,None,None]*v)
        # glTF Y-up -> Blender Z-up.
        pts=pts[:,:,[0,2,1]];pts[:,:,1]*=-1
        rad=np.broadcast_to((.000037*(1-.8*t))[None,:],(f,len(t)))
        make_curves("Probe guide "+str(k),pts,rad,mat);count+=f
    render(out/"native_hair_probe.png",(0,.11,1.40),.88,180,(960,960),96)
    # 75 mm macro: a 74 micron fiber spans about 1.18 px at 1200 px resolution.
    # Render strand-scale evidence in addition to the full curl silhouette.
    render(out/"native_hair_macro.png",(-.15,.104,1.432),.075,180,(1200,1200),256)
    render(out/"native_hair_macro_oblique.png",(-.15,.104,1.432),.075,145,(1200,1200),256)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"native_hair_probe.blend"))
    (out/"hair_probe.json").write_text(json.dumps({"scope":"selected guide optical fixture, not full model","strands":count,"shader":"Principled Hair BSDF MELANIN","engine":"CYCLES","geometry_nodes":True,"image_sha256":sha(out/"native_hair_probe.png"),"macro_sha256":sha(out/"native_hair_macro.png"),"oblique_macro_sha256":sha(out/"native_hair_macro_oblique.png"),"macro_span_m":.075,"macro_samples":256},indent=2))
class GLB:
    def __init__(self,p):
        self.f=open(p,"rb");magic,ver,total=struct.unpack("<4sII",self.f.read(12));assert magic==b"glTF" and ver==2 and total==Path(p).stat().st_size
        n,tag=struct.unpack("<I4s",self.f.read(8));assert tag==b"JSON";self.d=json.loads(self.f.read(n));n,tag=struct.unpack("<I4s",self.f.read(8));assert tag==b"BIN\0";self.offset=self.f.tell()
        import mmap
        self.mm=mmap.mmap(self.f.fileno(),0,access=mmap.ACCESS_READ);self.parents={c:i for i,n in enumerate(self.d["nodes"]) for c in n.get("children",[])};self.world={}
    def acc(self,i,normalize=True):
        a=self.d["accessors"][i];b=self.d["bufferViews"][a["bufferView"]];dt={5126:"<f4",5125:"<u4",5123:"<u2",5122:"<i2",5121:"u1",5120:"i1"}[a["componentType"]]
        k={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]];z=np.dtype(dt).itemsize
        v=np.ndarray((a["count"],k),dt,buffer=self.mm,offset=self.offset+b.get("byteOffset",0)+a.get("byteOffset",0),strides=(b.get("byteStride",k*z),z))
        if normalize and a.get("normalized"):return np.maximum(v.astype(float)/np.iinfo(v.dtype).max,-1)
        return v
    def wm(self,i):
        if i in self.world:return self.world[i]
        n=self.d["nodes"][i];m=np.eye(4)
        if "matrix" in n:m=np.array(n["matrix"]).reshape(4,4,order="F")
        else:
            q=n.get("rotation",[0,0,0,1]);m[:3,:3]=np.array(Quaternion((q[3],*q[:3])).to_matrix())@np.diag(n.get("scale",[1,1,1]));m[:3,3]=n.get("translation",[0,0,0])
        if i in self.parents:m=self.wm(self.parents[i])@m
        self.world[i]=m;return m
    def matrices(self,i):
        n=self.d["nodes"][i];s=self.d["skins"][n["skin"]];return np.array([self.wm(j) for j in s["joints"]])@self.acc(s["inverseBindMatrices"]).reshape(-1,4,4).transpose(0,2,1)
    def bundles(self):
        for i,n in enumerate(self.d["nodes"]):
            if "mesh" not in n:continue
            m=self.d["meshes"][n["mesh"]]
            if not m.get("name","").startswith("V809 coherent"):continue
            assert len(m["primitives"])==1,"unexpected support mesh or topology"
            a=m["primitives"][0]["attributes"];p=self.acc(a["POSITION"]);uv=self.acc(a["TEXCOORD_0"]);r=len(np.unique(uv[:,0]));assert len(p)%(3*r)==0
            f=len(p)//(3*r);assert f>0 and r>10
            pp=p.reshape(f,r,3,3).astype(float);center=pp.mean(2)
            j=self.acc(a["JOINTS_0"],False).reshape(f,r,3,4);w=self.acc(a["WEIGHTS_0"]).reshape(f,r,3,4)
            assert np.array_equal(j,np.broadcast_to(j[0,:,0][None,:,None,:],j.shape));assert np.max(abs(w-w[0,:,0][None,:,None,:]))<1e-7
            j0=j[0,:,0];w0=w[0,:,0];sk=self.matrices(i);mats=np.sum(w0[:,:,None,None]*sk[j0],axis=1)/w0.sum(1)[:,None,None]
            posed=np.einsum("rij,frj->fri",mats[:,:3,:3],center)+mats[None,:,:3,3]
            radius=np.median(np.linalg.norm(pp-center[:,:,None,:],axis=-1),axis=2)
            yield i,n,m,a,pp,center,posed,radius
def production(source,out):
    assert sha(source)==SRC_SHA
    glb=GLB(source)
    bpy.ops.import_scene.gltf(filepath=str(source))
    # Hide only the exact legacy mesh bundles from native optical scene; keep their portable copy intact.
    old=[o for o in bpy.context.scene.objects if o.type=="MESH" and "V809 coherent" in (o.name+" "+o.data.name)]
    if len(old)!=114:raise RuntimeError("native groom object identity mismatch: "+str(len(old)))
    for o in old:o.hide_render=True
    mat=hair_material();count=0;bundles=0
    for i,n,m,a,pp,center,posed,radius in glb.bundles():
        p=posed[:,:,[0,2,1]].copy();p[:,:,1]*=-1
        make_curves(m["name"]+" | native",p,np.clip(radius,.000008,.000065),mat)
        count+=len(p);bundles+=1
    assert bundles==114 and count==28080
    # Save native .blend separately: current curves are static posed optical conversion, not dynamic rig.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"native_groom_static.blend"))
    render(out/"native_groom_front.png",(0,-.04,1.66),.45,0)
    render(out/"native_groom_back.png",(0,.05,1.39),1.0,180)
    render(out/"native_groom_macro.png",(-.15,.104,1.432),.075,180,(1200,1200),256)
    (out/"native_groom.json").write_text(json.dumps({"source_sha256":SRC_SHA,"bundles":bundles,"strands":count,"native_hair_bsdf":True,"geometry_nodes":True,"dynamic":False,"release_allowed":False,"scope":"actual complete donor with native static groom, not geometry resemblance acceptance"},indent=2))
if __name__=="__main__":
    a=sys.argv[sys.argv.index("--")+1:];assert bpy.app.version[:3]==(4,5,3)
    out=Path(a[-1]).resolve();out.mkdir(parents=True,exist_ok=True);bpy.ops.wm.read_factory_settings(use_empty=True)
    if a[0]=="probe":probe(out)
    elif a[0]=="production":production(Path(a[1]).resolve(),out)
    else:raise RuntimeError("unknown mode")

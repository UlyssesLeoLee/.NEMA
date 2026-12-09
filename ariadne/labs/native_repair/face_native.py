"""Native two-view ARAP adapter. Actual evaluated surface constraints; no old portrait or arbitrary face smoothing."""
import bpy,sys,json,math,hashlib,subprocess
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT.parent/"v814"))
from blender_bridge import coords,jacobian,apply_delta,quality,get_key
from native_hair import sha,SRC_SHA
CENTER=np.array([0.,-.07,1.68]);RES=800;SPAN=.4
def axes(az):
    a=math.radians(az)
    return np.array([math.cos(a),math.sin(a),0.]),np.array([0.,0.,1.]),np.array([math.sin(a),-math.cos(a),0.])
def project(v,az):
    r,u,f=axes(az);v=np.asarray(v)-CENTER
    return np.column_stack([RES/2+(v@r)*RES/SPAN,RES/2-(v@u)*RES/SPAN])
def load(src,exact=True):
    if exact and sha(src)!=SRC_SHA:raise RuntimeError("wrong source")
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(src));bpy.context.view_layer.update()
def body():
    a=[o for o in bpy.context.scene.objects if o.type=="MESH" and "independent adult anatomy" in (o.name+" "+o.data.name).lower()]
    if len(a)!=1:raise RuntimeError("body semantic identity mismatch")
    return a[0]
def draw_views(out):
    out.mkdir(parents=True,exist_ok=True)
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=32;sc.cycles.use_denoising=False
    sc.render.resolution_x=sc.render.resolution_y=RES;sc.render.resolution_percentage=100;sc.view_settings.view_transform="AgX"
    sc.world=bpy.data.worlds.new("Face neutral world");sc.world.use_nodes=True;sc.world.node_tree.nodes["Background"].inputs[0].default_value=(.14,.14,.14,1);sc.world.node_tree.nodes["Background"].inputs[1].default_value=.35
    vl=sc.view_layers[0];vl.use_pass_z=True;vl.use_pass_normal=True;vl.use_pass_object_index=True
    sem={}
    for i,o in enumerate((o for o in sc.objects if o.type in {"MESH","CURVES"}),1):
        o.pass_index=i;sem[str(i)]=o.name
    camd=bpy.data.cameras.new("Face camera");camd.type="ORTHO";camd.ortho_scale=SPAN
    cam=bpy.data.objects.new("Face camera",camd);sc.collection.objects.link(cam);sc.camera=cam
    lights=[]
    for name,power,size in [("Key",65,.65),("Fill",28,.55),("Rim",70,.46)]:
        d=bpy.data.lights.new("Face "+name,"AREA");d.energy=power;d.shape="DISK";d.size=size
        o=bpy.data.objects.new("Face "+name,d);sc.collection.objects.link(o);lights.append(o)
    manifest={}
    for name,az in [("front",0),("side",90)]:
        r,u,f=axes(az);cam.location=Vector(CENTER+f*.8);cam.rotation_euler=(Vector(CENTER)-cam.location).to_track_quat("-Z","Y").to_euler()
        for o,(x,y,z) in zip(lights,[(-.55,.85,.55),(.6,.52,.16),(.45,-.48,.50)]):
            o.location=Vector(CENTER+x*r+y*f+z*u);o.rotation_euler=(Vector(CENTER)-o.location).to_track_quat("-Z","Y").to_euler()
        bpy.context.view_layer.update()
        # RGB, native Z, native Normal and object-index pass in one multilayer EXR render.
        sc.render.image_settings.file_format="OPEN_EXR_MULTILAYER";sc.render.image_settings.color_depth="32"
        exr=out/(name+".exr");sc.render.filepath=str(exr);bpy.ops.render.render(write_still=True)
        assert exr.is_file() and exr.stat().st_size>1000
        sc.render.image_settings.file_format="PNG";sc.render.image_settings.color_depth="8"
        png=out/(name+".png");bpy.data.images["Render Result"].save_render(str(png),scene=sc)
        assert png.is_file() and png.stat().st_size>1000
        manifest[name]=dict(azimuth=az,center=CENTER.tolist(),ortho_scale=SPAN,resolution=[RES,RES],camera_matrix=[list(x) for x in cam.matrix_world],png_sha256=sha(png),exr_sha256=sha(exr),passes=["Combined","Depth","Normal","IndexOB"])
    (out/"cameras.json").write_text(json.dumps(dict(views=manifest,objects=sem,scope="actual rendered model; target 2D depth/normal unknown"),indent=2))
def solve(o,reg,solver,out,fixture=False):
    before,J=jacobian(o);o.data.calc_loop_triangles();tri=np.array([list(t.vertices) for t in o.data.loop_triangles],int)
    tree=BVHTree.FromPolygons([Vector(p) for p in before],tri.tolist(),all_triangles=True)
    observations=[];reject=[]
    for view in reg["views"]:
        az=view["azimuth"];assert view["center"]==CENTER.tolist() and view["width"]==RES and view["height"]==RES and view["ortho_scale"]==SPAN
        right,up,forward=axes(az)
        for p in view["points"]:
            if p["anchor"]:continue
            x,y=p["source"];origin=CENTER+right*((x+.5-RES/2)*SPAN/RES)+up*((RES/2-y-.5)*SPAN/RES)+forward*2
            h,no,idx,dist=tree.ray_cast(Vector(origin),Vector(-forward),4)
            if h is None:reject.append([az,p["label"],"miss"]);continue
            hit,co,nr,fi,ob,matrix=bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(),Vector(origin),Vector(-forward),distance=4)
            if hit and ob.original!=o and (co-Vector(origin)).length<dist-.001:
                reject.append([az,p["label"],"occluded"]);continue
            hp=np.array(h)
            if not fixture and not(1.56<hp[2]<1.80 and hp[1]<-.035):
                reject.append([az,p["label"],"outside anterior face"]);continue
            ids=tri[idx];a,b,c=before[ids];bc=np.linalg.lstsq(np.column_stack([b-a,c-a]),hp-a,rcond=None)[0];bc=np.r_[1-bc.sum(),bc]
            if bc.min()<-.005:raise RuntimeError("invalid barycentric")
            observations.append((az,p,ids,bc,hp))
    for az in [0,90]:
        if sum(a[0]==az for a in observations)<(2 if fixture else 4):raise RuntimeError("not enough visible observations in "+str(az))
    # ARAP is on native rest coordinates. Project each rest displacement through the evaluated
    # armature Jacobian and barycentric surface coordinates into both image planes.
    rest=get_key(o.data.shape_keys.reference_key) if o.data.shape_keys else np.array([v.co[:] for v in o.data.vertices],float)
    _,groups=np.unique(np.round(rest,6),axis=0,return_inverse=True);ng=int(groups.max()+1)
    restg=np.zeros((ng,3));np.add.at(restg,groups,rest);restg/=np.bincount(groups)[:,None]
    active=np.zeros(len(rest),bool)
    for az,p,ids,bc,hp in observations:active|=np.linalg.norm(before-hp,axis=1)<(.07 if fixture else .052)
    if not fixture:active&=(before[:,2]>1.55)&(before[:,2]<1.82)&(before[:,1]<-.015)
    ag=np.zeros(ng,bool);np.logical_or.at(ag,groups,active)
    # Exact pinned unknowns outside the ROI; edges incident to active nodes carry the boundary.
    edges=np.unique(np.sort(np.array([(groups[e.vertices[0]],groups[e.vertices[1]]) for e in o.data.edges],int),axis=1),axis=0)
    edges=edges[(edges[:,0]!=edges[:,1])&(ag[edges[:,0]]|ag[edges[:,1]])]
    involved=np.unique(np.r_[np.flatnonzero(ag),edges.ravel()]);remap=np.full(ng,-1,int);remap[involved]=np.arange(len(involved))
    rows=[]
    for az,p,ids,bc,hp in observations:
        r,u,f=axes(az)
        for k,axis in enumerate([r,-u]):
            terms={}
            for j,i in enumerate(ids):
                idx=remap[groups[i]]
                if idx<0:continue
                terms[idx]=terms.get(idx,np.zeros(3))+axis@J[i]*bc[j]*RES/SPAN/1000
            if terms:rows.append((p["weight"],float(np.clip(p["target"][k]-p["source"][k],-30,30)),terms))
    with (out/"arap_problem.txt").open("w") as f:
        print(len(involved),len(edges),len(rows),.65,.02,8.,file=f)
        for i in involved:print(*(restg[i]*1000),int(not ag[i]),file=f)
        for i,j in edges:print(remap[i],remap[j],1.,file=f)
        for w,rhs,terms in rows:print(w,rhs,len(terms),*(x for i,a in terms.items() for x in [i,*a]),file=f)
    rr=subprocess.run([str(solver),str(out/"arap_problem.txt"),str(out/"delta.txt")],check=True,capture_output=True,text=True)
    ds=np.loadtxt(out/"delta.txt",skiprows=1).reshape(-1,3)/1000
    assert len(ds)==len(involved) and np.isfinite(ds).all() and np.linalg.norm(ds,axis=1).max()<=.008001
    dd=np.zeros((ng,3));dd[involved]=ds;assert np.max(abs(dd[~ag]))<1e-10
    delta=dd[groups];pred=np.einsum("nij,nj->ni",J,delta)
    def loss(pos):
        by={}
        for az,p,ids,bc,hp in observations:
            q=project((pos[ids]*bc[:,None]).sum(0)[None,:],az)[0]
            # Use the actual projection displacement, not the half-pixel offset of a seed ray.
            old=project((before[ids]*bc[:,None]).sum(0)[None,:],az)[0]
            e=q-old+np.array(p["source"])-np.array(p["target"])
            by.setdefault(az,[]).append(float(e@e))
        return {str(k):float(np.sqrt(np.mean(v))) for k,v in by.items()}
    initial=loss(before)
    attachment_data=[]
    if not fixture:
        for ob in bpy.context.scene.objects:
            if ob==o or ob.type!="MESH":continue
            name=(ob.name+" "+ob.data.name).lower()
            if not any(k in name for k in ["lash fibers","upper lashes","aperture eyeliner","brow hair"]):continue
            v,A=jacobian(ob);ob.data.calc_loop_triangles();it=np.array([list(t.vertices) for t in ob.data.loop_triangles],int)
            desired=np.zeros_like(v);distance=np.full(len(v),.02)
            for j,p in enumerate(v):
                co,n,idx,dist=tree.find_nearest(Vector(p),.020)
                if co is None:continue
                ids=tri[idx];a,b,c=before[ids];bc=np.linalg.lstsq(np.column_stack([b-a,c-a]),np.array(co)-a,rcond=None)[0];bc=np.r_[1-bc.sum(),bc]
                desired[j]=(pred[ids]*bc[:,None]).sum(0);distance[j]=dist
            if not (np.linalg.norm(desired,axis=1)>1e-9).any():continue
            parent=np.arange(len(v))
            def root(i):
                while parent[i]!=i:
                    parent[i]=parent[parent[i]];i=parent[i]
                return i
            for e in ob.data.edges:
                a,b=map(int,e.vertices);a,b=root(a),root(b)
                if a!=b:parent[b]=a
            groups={}
            for i in range(len(v)):groups.setdefault(root(i),[]).append(i)
            attachment_data.append((ob,v,A,it,desired,distance,list(groups.values())))
    for s in [1.,.5,.25,.125,.0625]:
        try:q=quality(before,before+pred*s,tri)
        except RuntimeError:continue
        after=loss(before+pred*s)
        if not all(after[k]<initial[k]*.99 for k in initial):continue
        attachments=[];attach_ok=True
        for ob,v,A,it,desired,distance,groups in attachment_data:
            raw=desired*s;dw=raw.copy()
            for group in groups:
                idx=np.array(group,int);x=v[idx];y=x+raw[idx]
                weights=1/np.maximum(distance[idx],.0004);weights/=weights.sum()
                cx=(x*weights[:,None]).sum(0);cy=(y*weights[:,None]).sum(0)
                cov=((x-cx)*weights[:,None]).T@(y-cy)
                U,_,Vt=np.linalg.svd(cov);R=Vt.T@U.T
                if np.linalg.det(R)<0:Vt[-1]*=-1;R=Vt.T@U.T
                if len(idx)<3 or np.linalg.norm(cov)<1e-14:R=np.eye(3)
                dw[idx]=(x-cx)@R.T+cy-x
            mismatch=float(np.max(np.linalg.norm(dw-raw,axis=1)))
            if mismatch>.0012:attach_ok=False;print("attachment correspondence rollback",ob.name,s,mismatch,flush=True);break
            active_a=np.linalg.norm(dw,axis=1)>1e-9
            if not active_a.any():continue
            ld=np.zeros_like(dw)
            try:
                ld[active_a]=np.linalg.solve(A[active_a],dw[active_a,:,None])[:,:,0]
                if np.linalg.norm(ld,axis=1).max()>.009:raise RuntimeError("cosmetic transfer exceeded step")
                quality(v,v+dw,it)
            except (RuntimeError,np.linalg.LinAlgError) as exc:
                attach_ok=False;print("attachment quality rollback",ob.name,s,str(exc),flush=True);break
            attachments.append((ob,ld,v,it))
        if attach_ok:break
    else:raise RuntimeError("no admissible joint body-and-attachment ARAP candidate")
    apply_delta(o,delta*s)
    actual=coords(o);q=quality(before,actual,tri);end=loss(actual)
    if not all(end[k]<initial[k]*.99 for k in initial):raise RuntimeError("native applied coordinates lost projection gain")
    for ob,ld,v,it in attachments:apply_delta(ob,ld);quality(v,coords(ob),it)
    report=dict(scope="native two-view coarse rest mesh ARAP; no fine identity or dynamic morph certification",observations=[dict(view=a[0],label=a[1]["label"]) for a in observations],rejected=reject,initial_rms=initial,actual_rms=end,step=s,triangles=q,attachments=[x[0].name for x in attachments],solver_log=rr.stdout,art_approved=False)
    (out/"native_face_geometry.json").write_text(json.dumps(report,indent=2));return report
def fixture(solver,out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.09,location=(0,-.07,1.68));ob=bpy.context.object
    views=[]
    for az in [0,90]:
        rows=[]
        for i,(x,y) in enumerate([(380,370),(420,390),(390,430),(410,450)]):
            rows.append(dict(label=str(i),source=[x,y],target=[x+3,y-2],anchor=False,weight=1.))
        views.append(dict(azimuth=az,center=CENTER.tolist(),width=RES,height=RES,ortho_scale=SPAN,points=rows))
    solve(ob,dict(views=views),solver,out,True)
    # Exercise the native 2.5D pass writer, not just the solver.
    draw_views(out/"fixture_passes")
def main():
    a=sys.argv[sys.argv.index("--")+1:];assert bpy.app.version[:3]==(4,5,3)
    out=Path(a[-1]).resolve();out.mkdir(parents=True,exist_ok=True)
    if a[0]=="fixture":fixture(Path(a[1]).resolve(),out);return
    src=Path(a[1]).resolve();load(src,a[0]!="render_candidate")
    if a[0] in ("prepare","render_candidate"):draw_views(out);return
    reg=json.loads(Path(a[2]).read_text());assert reg["reference_sha256"]=="315fd3333339d620fa9a6946bfcef1747ee79747424adab7bb5b674ff5eeb26f"
    solve(body(),reg,Path(a[3]).resolve(),out)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"native_face_NOT_FINAL.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out/"native_face_NOT_FINAL.glb"),export_format="GLB",export_animations=True,export_skins=True,export_morph=True)
if __name__=="__main__":main()

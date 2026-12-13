"""Blender evaluated-scene audit: full-scene renders, explicit collision gate.
Arguments after --: --glb path --out dir --views 3|26|122 --resolution N.
No synthetic animation is called a cloth validation.
"""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def main():
    p=argparse.ArgumentParser();p.add_argument('--glb',required=True);p.add_argument('--out',required=True);p.add_argument('--views',type=int,choices=[3,26,122],default=3);p.add_argument('--resolution',type=int,default=480);p.add_argument('--region-config');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(Path(a.glb).resolve()))
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=12
    scene.render.resolution_x=scene.render.resolution_y=a.resolution;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX'
    meshes=[o for o in scene.objects if o.type=='MESH' and not o.hide_render and o.visible_get()]
    if not meshes:raise RuntimeError('no visible meshes')
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[o.evaluated_get(dg).matrix_world@Vector(c) for o in meshes for c in o.evaluated_get(dg).bound_box]
    lo=Vector([min(p[i] for p in pts) for i in range(3)]);hi=Vector([max(p[i] for p in pts) for i in range(3)])
    center=(lo+hi)/2;extent=max(hi-lo)
    if not math.isfinite(extent) or extent<=0:raise RuntimeError('invalid scene bounds')
    world=bpy.data.worlds.new('Review world');scene.world=world;world.use_nodes=True;world.node_tree.nodes.get('Background').inputs[0].default_value=(.16,.16,.16,1);world.node_tree.nodes.get('Background').inputs[1].default_value=.6
    for i,offset in enumerate([(2,-4,4),(-3,-1,2),(1,4,3)]):
        light=bpy.data.lights.new('Review light '+str(i),'AREA');light.energy=500*extent**2;light.shape='DISK';light.size=extent*1.3
        o=bpy.data.objects.new(light.name,light);scene.collection.objects.link(o);o.location=center+Vector(offset)*extent;o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('ReviewCamera');cam.type='ORTHO';cam.clip_end=extent*20;cam.clip_start=max(extent*.0001,.00001)
    o=bpy.data.objects.new('ReviewCamera',cam);scene.collection.objects.link(o);scene.camera=o
    cfg=json.loads(Path(a.region_config).read_text()) if a.region_config else {}
    regions=cfg.get('regions',{'full_body':{'center':list(center),'extent':extent}})
    view_angles=[(0,0),(45,0),(90,0)] if a.views==3 else ([(az,el) for el in ([0] if a.views==26 else [-60,-30,0,30,60]) for az in range(0,360,15)]+[(0,90),(0,-90)])
    view_log=[]
    # Save actual depth/normal passes as multilayer EXR in addition to RGB.
    scene.view_layers[0].use_pass_z=True;scene.view_layers[0].use_pass_normal=True
    for region,rc in regions.items():
        if not region.replace('_','').isalnum():raise ValueError('unsafe region name')
        c=Vector(rc['center']);e=float(rc['extent']);assert e>0
        cam.ortho_scale=e*1.22
        for az,el in view_angles:
            ar,er=math.radians(az),math.radians(el);direction=Vector((math.sin(ar)*math.cos(er),-math.cos(ar)*math.cos(er),math.sin(er)))
            o.location=c+direction*e*3.5;o.rotation_euler=(c-o.location).to_track_quat('-Z','Y').to_euler()
            bpy.context.view_layer.update()
            stem=out/f'{region}_{az:03d}_{el:+03d}'
            scene.render.image_settings.file_format='OPEN_EXR_MULTILAYER';scene.render.filepath=str(stem)+'.exr';bpy.ops.render.render(write_still=True)
            scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';bpy.data.images['Render Result'].save_render(str(stem)+'.png',scene=scene)
            view_log.append({'region':region,'azimuth':az,'elevation':el,'center':list(c),'orthographic_scale':cam.ortho_scale,'camera_world':[list(r) for r in o.matrix_world]})
    report={'blender':bpy.app.version_string,'views':view_log,'mesh_count':len(meshes),'artistic_acceptance':'NOT_ACCEPTED','dynamic_acceptance':'BLOCK','dynamic_reason':'No reviewed body/garment mapping and 720-frame physical test contract.'}
    # Collision is assessed on actual evaluated geometry; intersection counts are not a pressure metric.
    def get(name):
        obj=bpy.data.objects.get(name)
        if obj is None or obj.type!='MESH':raise RuntimeError('Missing mesh '+name)
        return obj
    if cfg.get('body') and cfg.get('garments'):
        body=get(cfg['body']);garments=[get(n) for n in cfg['garments']]
        def bvh(obj):
            dg=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(dg);m=ev.to_mesh()
            try:
                m.calc_loop_triangles();return BVHTree.FromPolygons([ev.matrix_world@v.co for v in m.vertices],[tuple(t.vertices) for t in m.loop_triangles],all_triangles=True)
            finally:ev.to_mesh_clear()
        def collision(frame):
            scene.frame_set(frame);b=bvh(body)
            return {'frame':frame,'intersections':{g.name:len(b.overlap(bvh(g))) for g in garments}}
        report['static_collision']=collision(scene.frame_current)
        tests=cfg.get('motion_tests',[]);total=sum(int(t['end'])-int(t['start'])+1 for t in tests)
        actions=[a.name for a in bpy.data.actions];report['available_actions']=actions
        if total>=720 and len(tests)==5 and cfg.get('armature') and all(t['action'] in actions for t in tests) and all(any(m.type=='CLOTH' for m in g.modifiers) for g in garments) and any(m.type=='COLLISION' for m in body.modifiers):
            rig=bpy.data.objects[cfg['armature']];rig.animation_data_create();rows=[]
            for t in tests:
                if int(t['end'])<int(t['start']):raise ValueError('frame range')
                rig.animation_data.action=bpy.data.actions[t['action']]
                for frame in range(int(t['start']),int(t['end'])+1):
                    r=collision(frame);r['action']=t['action'];rows.append(r)
            report['collision_rows']=rows;report['dynamic_acceptance']='FAIL' if any(any(r['intersections'].values()) for r in rows) else 'REVIEW_REQUIRED'
            report['dynamic_reason']='Evaluated intersections only; independently verify cloth cache reset/bake, signed clearance, rig weights, visual continuity.'
    (out/'blender_audit.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()

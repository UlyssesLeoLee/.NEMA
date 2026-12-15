//! Native proxy probe, not a GLB solver or artistic acceptance.
use gvpe_math::Vec3;
use gvpe_runtime::{BodyDesc, JointSpec, World, WorldConfig};
use uai_core::{Mesh, MeshInput, PipelineConfig, run_pipeline};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Candidate limb chain, translated into a local diagnostic frame.
    // Real segment lengths from V1053, rounded to 1 um; no character mesh is published.
    let lengths = [0.080754_f32, 0.322091, 0.221617, 0.198015];
    let dirs = [
        Vec3::new(-0.0729,-0.8913,0.4475),
        Vec3::new(-0.0849,-0.9880,0.1289),
        Vec3::new(-0.1305,-0.9899,0.0554),
        Vec3::new(-0.1609,-0.9689,0.1881),
    ];
    let mut p = vec![Vec3::new(0.0,0.9,0.0)];
    for i in 0..4 {
        let d=dirs[i]; let n=(d.x*d.x+d.y*d.y+d.z*d.z).sqrt();
        p.push(p[i]+d*(lengths[i]/n));
    }
    // Rigin native OBJ ingestion works on a joint-proxy marker, not GLB auto-rig.
    let proxy = std::env::temp_dir().join("ariadne_joint_proxy.obj");
    std::fs::write(&proxy,"v 0 0 0\nv 0.01 0 0\nv 0 0.01 0\nf 1 2 3\n")?;
    let input = MeshInput::from_file(&proxy)?;
    let mesh = Mesh::parse(&input)?;
    assert_eq!(mesh.triangle_count(),1);
    println!("RIGIN_NATIVE_MESH_PARSE vertices={} triangles={}",mesh.vertex_count(),mesh.triangle_count());
    match run_pipeline(&input,&PipelineConfig::default()) {
        Err(e) => println!("RIGIN_RIG_PIPELINE_BLOCKED: {e}"),
        Ok(_) => println!("RIGIN_RIG_PIPELINE_RETURNED_OUTPUT_UNVALIDATED"),
    }
    let mut cfg = WorldConfig::default();
    cfg.gravity = Vec3::new(0.,0.,0.);
    cfg.substeps=4; cfg.iterations=20;
    let mut w = World::new(cfg);
    let mut ids=Vec::new();
    for (i,&v) in p.iter().enumerate() {
        let mass=if i==0 || i==4 {0.0} else {1.0};
        let v=if i==2 {v+Vec3::new(0.008,0.003,0.)} else {v};
        ids.push(w.add_body(BodyDesc::sphere(v,0.001,mass))?);
    }
    for i in 0..4 {
        let spec=JointSpec::Distance {
            body_a:w.handle(ids[i]).unwrap(),body_b:w.handle(ids[i+1]).unwrap(),
            anchor_a:Vec3::new(0.,0.,0.),anchor_b:Vec3::new(0.,0.,0.),
            rest_length:lengths[i],compliance:0.0
        };
        w.add_joint(spec)?;
    }
    let error=|w:&World| -> f32 {
        (0..4).map(|i| {
            let a=w.transform(ids[i]).unwrap().0; let b=w.transform(ids[i+1]).unwrap().0;
            let d=b-a; ((d.x*d.x+d.y*d.y+d.z*d.z).sqrt()-lengths[i]).abs()
        }).fold(0.0_f32,f32::max)
    };
    let before=error(&w); let mut rows=0;
    for _ in 0..240 { rows+=w.step(1.0/60.0)?.joint_rows; }
    let after=error(&w);
    println!("PHYSIS_NATIVE_JOINT_PROBE before_m={before:.9} after_m={after:.9} joint_rows={rows}");
    assert!(rows>0 && after.is_finite() && after<=before && after<0.003);
    println!("NATIVE_PROXY_VALIDATION_ONLY; no GLB mutation or cloth certification");
    Ok(())
}

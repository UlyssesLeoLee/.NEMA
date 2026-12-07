from common import *
import json, shutil, hashlib
out=Path("sculpt-evidence"); tr=Path("train"); ev=Path("sealed")
tr.mkdir(exist_ok=True);ev.mkdir(exist_ok=True)
for name in ("source.ply","native.json","head_source.blend","source-sha256.txt","LICENSE.ASSETS.md"):
    shutil.copy2(out/name,tr/name)
shutil.copy2(out/"target.ply",ev/"target.ply")
src=scene(tr/"source.ply"); tgt=scene(ev/"target.ply")
v,f=data(src); target,tf=data(tgt)
assert np.array_equal(f,tf)
meta=json.loads((out/"native.json").read_text()); ids=np.asarray(meta["source_ids"]); scale=meta["source_scale"]
def morph(path):
    a=np.zeros((19158,3),dtype=np.float32)
    for l in path.read_text().splitlines():
        x=l.split()
        if x and not x[0].startswith("#"): a[int(x[0])]=[float(y) for y in x[1:]]
    return a[ids][:,[0,2,1]]*np.array([1,-1,1],dtype=np.float32)/scale
# Independent parameter basis; exact target morph files are excluded.
basis_names=["chin-bones-decr","chin-height-decr","chin-jaw-drop-decr","nose-scale-horiz-decr","nose-nostrils-width-decr","nose-point-up","mouth-scale-vert-incr","mouth-cupidsbow-width-incr","mouth-dimples-out","mouth-lowerlip-volume-incr","mouth-trans-up"]
basis=np.stack([morph(Path("source")/(n+".target")).reshape(-1) for n in basis_names])
assert np.all(np.linalg.norm(basis,axis=1)>0)
np.save(tr/"basis.npy",basis)
(tr/"basis.json").write_text(json.dumps(basis_names))
target_names=["chin-width-decr","nose-point-width-decr","mouth-cupidsbow-incr","mouth-angles-up"]
masks=np.stack([np.linalg.norm(morph(Path("source")/(n+".target")),axis=1)>1e-5 for n in target_names])
assert np.all(masks.sum(axis=1)>5)
np.savez(ev/"feature_masks.npz",masks=masks,names=np.array(target_names))
for i in range(len(ANGLES)):
    folder=tr if i in TRAIN else ev
    for seed in SEEDS:
        ref=np.asarray(render(tgt,i,seed)).copy()
        np.save(folder/f"reference_{i}_{seed}.npy",ref)
        if seed==SEEDS[0]:mi.util.write_bitmap(str(folder/f"reference_{i}.png"),mi.TensorXf(ref))
# Validation images are sealed; optimization never sees them. Candidate ranking uses training only.
manifest={"angles":ANGLES,"train":list(TRAIN),"validation":list(VALID),"holdout":list(TEST),"resolution":SIZE,"evaluation_spp":SPP,"seeds":SEEDS,"scope":"real head topology synthetic morph benchmark","gate":"all 7 view MAEs and global + each feature RMS improve >=5%; zero normal reversal proxy or degenerate faces; no new nonadjacent BVH overlap; not product approval"}
for folder in (tr,ev):
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2))

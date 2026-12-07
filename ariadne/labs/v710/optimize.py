from common import *
import sys,json
mode=sys.argv[1]
assert mode in ("basis","large_steps")
tr=Path("train");out=Path("candidate");out.mkdir(exist_ok=True)
assert not Path("sealed").exists(),"Evaluator data must not be staged"
s=scene(tr/"source.ply");p=mi.traverse(s);v,f=data(s)
initial=dr.detach(p["shape.vertex_positions"])
refs={i:mi.TensorXf(np.load(tr/f"reference_{i}_{SEEDS[0]}.npy")) for i in TRAIN}
opt=mi.ad.Adam(lr=.035 if mode=="basis" else .008,uniform=True)
if mode=="basis":
    b=np.load(tr/"basis.npy")
    basis=[mi.Float(x) for x in b]
    opt["x"]=dr.zeros(mi.Float,len(basis))
    def vertices(x):
        y=initial
        for j,a in enumerate(basis):y=y+a*dr.gather(mi.Float,x,mi.UInt32(j))
        return y
else:
    ls=mi.ad.LargeSteps(initial,p["shape.faces"],15)
    opt["x"]=ls.to_differential(initial)
    def vertices(x):return ls.from_differential(x)
def set_v(x):
    p["shape.vertex_positions"]=vertices(x);p.update()
def loss_image(i,seed,spp=32):
    a=render(s,i,seed,spp,p)
    return dr.mean(dr.abs(a-refs[i]).array)
def scores():
    return [float(np.mean(np.abs(np.asarray(render(s,i,seed))-np.load(tr/f"reference_{i}_{seed}.npy")))) for i in TRAIN for seed in SEEDS]
# Verify a deterministic directional derivative of the regularized smooth geometry map.
x=opt["x"]
direction=np.random.default_rng(710).normal(size=len(x)).astype(np.float32);direction/=np.linalg.norm(direction)
q=mi.Float(direction)
def probe(z):return dr.mean(dr.square(vertices(z)-initial+0.001))
a=dr.detach(x);dr.enable_grad(a);dr.backward(probe(a));analytic=float(dr.sum(dr.grad(a)*q)[0])
eps=.01
fd=(float(probe(dr.detach(x)+eps*q)[0])-float(probe(dr.detach(x)-eps*q)[0]))/(2*eps)
gradient=dict(scope="smooth geometry-map derivative only, not image visibility gradient",analytic=analytic,finite_difference=fd,epsilon=eps,absolute_error=abs(analytic-fd))
assert np.isfinite([analytic,fd]).all()
set_v(x); before=scores()
best=np.array(x).copy(); best_score=float(np.mean(before)); history=[]
for it in range(30):
    training=[]
    for i in TRAIN:
        set_v(opt["x"])
        loss=loss_image(i,100+it*7+i)
        val=float(dr.detach(loss)[0]);assert math.isfinite(val)
        dr.backward(loss);opt.step();training.append(val)
        if mode=="basis":opt["x"]=dr.clip(opt["x"],-1.25,1.25)
    set_v(opt["x"])
    cur=data(s)[0]
    normals=normal_proxy(cur,f); old=normal_proxy(v,f)
    safe=np.isfinite(cur).all() and np.all(np.sum(normals*old,axis=1)>0) and np.all(np.linalg.norm(normals,axis=1)>1e-9)
    row={"round":it+1,"stochastic_losses":training,"safe_proxy":bool(safe)}
    if (it+1)%5==0 and safe:
        a=scores();row["train_eval"]=a
        if np.mean(a)<best_score:
            best=np.array(opt["x"]).copy();best_score=float(np.mean(a));row["checkpoint_selected"]=True
    history.append(row)
    (out/"progress.json").write_text(json.dumps(history,indent=2))
set_v(mi.Float(best));final,_=data(s);after=scores()
ply(out/"optimized.ply",final,f)
(out/"optimizer.json").write_text(json.dumps(dict(mode=mode,rounds=30,train_before=before,train_after=after,gradient_probe=gradient,selected_by="training only",holdout_access=False,release_allowed=False,ariadne_credit=0),indent=2))

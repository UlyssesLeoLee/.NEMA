from common import *
import json,sys,cv2
tr=Path("train");ev=Path("sealed");out=Path("evaluation");out.mkdir(exist_ok=True)
base=scene(tr/"source.ply");truth_s=scene(ev/"target.ply");v,f=data(base);truth,ft=data(truth_s)
m=np.load(ev/"feature_masks.npz")
def rms(x,mask=None):
    if mask is not None:return float(np.sqrt(np.mean(np.sum((x[mask]-truth[mask])**2,axis=1))))
    return float(np.sqrt(np.mean(np.sum((x-truth)**2,axis=1))))
def measure(s,label):
    losses=[];noise=[];edges=[]
    for i in range(len(ANGLES)):
        p=tr if i in TRAIN else ev
        rr=[np.load(p/f"reference_{i}_{seed}.npy") for seed in SEEDS]
        im=[np.asarray(render(s,i,seed)) for seed in SEEDS]
        losses.append(float(np.mean([np.mean(np.abs(a-b)) for a,b in zip(im,rr)])))
        noise.append(float(np.mean(np.abs(rr[0]-rr[1]))))
        mi.util.write_bitmap(str(out/f"{label}_{i}.png"),mi.TensorXf(im[0]))
        def edge(a):
            rgb=np.clip(a,0,1); g=cv2.cvtColor((rgb*255).astype(np.uint8),cv2.COLOR_RGB2GRAY);return cv2.Canny(g,25,75)>0
        a,b=edge(im[0]),edge(rr[0]);edges.append(float((a&b).sum()/max(1,(a|b).sum())))
    return losses,noise,edges
before,noise,eb=measure(base,"before");results={}
for mode in ("basis","large_steps"):
    s=scene(Path("candidates")/mode/"optimized.ply");x,fx=data(s)
    assert np.array_equal(f,fx) and np.array_equal(f,ft)
    after,_,ea=measure(s,mode)
    n0,n1=normal_proxy(v,f),normal_proxy(x,f)
    flips=int(np.sum(np.sum(n0*n1,axis=1)<=0));deg=int(np.sum(np.linalg.norm(n1,axis=1)<1e-9))
    feat={str(name):[rms(v,mask),rms(x,mask)] for name,mask in zip(m["names"],m["masks"])}
    passed=all(a<=b*.95 for a,b in zip(after,before)) and rms(x)<=rms(v)*.95 and all(a<=b*.95 for b,a in feat.values()) and flips==0 and deg==0
    results[mode]=dict(mae_before=before,mae_after=after,reference_seed_noise=noise,edge_iou_before=eb,edge_iou_after=ea,rms_before=rms(v),rms_after=rms(x),feature_rms=feat,normal_reversal_proxy=flips,degenerate_faces=deg,metric_gate=bool(passed),capability_pass=False,release_allowed=False)
(out/"metrics.json").write_text(json.dumps(results,indent=2))
print(json.dumps(results))

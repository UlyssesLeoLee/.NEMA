"""B00 isolated numerical capability test, not Ariadne geometry or art evidence.
Requires numpy/scipy. Dense registered observations, robust continuation, held-out camera.
"""
import json, numpy as np
from scipy.sparse import coo_matrix, eye, kron, vstack, diags, csr_matrix
from scipy.sparse.linalg import lsqr

def run():
    rng=np.random.default_rng(517)
    n=35
    u,v=np.meshgrid(np.linspace(-1,1,n),np.linspace(-1,1,n))
    x,y=u.ravel(),v.ravel(); N=len(x)
    base=np.c_[x,y,0.25*(1-x*x)*(1-y*y)]
    # Analytic fixture, not a human or a learned prior.
    truth=base+np.c_[0.035*np.sin(3*y)*(1-x*x),0.035*np.sin(3*x)*(1-y*y),0.13*np.exp(-9*(x*x+y*y))+0.035*np.sin(5*x)*np.cos(3*y)]
    edges=np.array([(i*n+j,i*n+j+1) for i in range(n) for j in range(n-1)]+[(i*n+j,(i+1)*n+j) for i in range(n-1) for j in range(n)])
    row=np.repeat(np.arange(len(edges)),2)
    L=coo_matrix((np.tile([1.,-1.],len(edges)),(row,edges.ravel())),shape=(len(edges),N)).tocsr()
    S=kron(L,eye(3),format='csr')
    def cam(a):
        t=np.deg2rad(a); return np.array([[np.cos(t),0,-np.sin(t)],[0,1,0],[np.sin(t),0,np.cos(t)]])
    def rmse(a,b):return float(np.sqrt(np.mean(np.sum((a-b)**2,axis=-1))))
    def solve(angles,depth):
        matrices=[]; targets=[]; sigmas=[]
        for a in angles:
            P=cam(a)[:3 if depth else 2]; obs=(truth-base)@P.T
            sigma=np.array([.002,.002,.008][:len(P)])
            obs=obs+rng.normal(size=obs.shape)*sigma
            bad=rng.choice(N,40,replace=False); obs[bad]+=rng.normal(0,.06,(len(bad),len(P)))
            matrices.append(kron(eye(N),csr_matrix(P),format='csr'))
            targets.append(obs.ravel()); sigmas.append(np.tile(sigma,N))
        A=vstack(matrices,format='csr'); b=np.concatenate(targets); sig=np.concatenate(sigmas)
        z=np.zeros(3*N); trace=[]
        # Strong coarse regularization -> target-dominant dense solve; robust Huber IRLS.
        for t in [.15,.35,.65,1.]:
            lam=1000*(1-t)+1
            for _ in range(5):
                residual=(A@z-b)/sig
                w=np.sqrt(np.minimum(1.,1.5/np.maximum(abs(residual),1e-12)))/sig
                Q=diags(w)@A
                aug=vstack([Q,np.sqrt(lam)*S,0.3*eye(3*N)],format='csr')
                new=lsqr(aug,np.r_[w*b,np.zeros(S.shape[0]+3*N)],atol=1e-7,btol=1e-7,iter_lim=300)[0]
                z=new
            trace.append({'t':t,'fixture_3d_rmse':rmse(base+z.reshape(-1,3),truth)})
        result=base+z.reshape(-1,3)
        return {'fit_angles':angles,'depth':depth,'3d_rmse':rmse(result,truth),'holdout_75deg_projection_rmse':rmse(result@cam(75)[:2].T,truth@cam(75)[:2].T),'trace':trace}
    baseline=rmse(base,truth)
    results={'scope':'synthetic registered analytic surface; no image rasterization, real anatomy, learned prior, or formal art credit','vertices':N,'baseline_3d_rmse':baseline,'single_2d':solve([0],False),'dense_2p5d':solve([0,35,-35],True),'formal_react_credit':0,'B00_CAPABILITY':'BLOCKED'}
    # Adversarial checks: depth nullspace, outlier robustness vs baseline, untouched view.
    results['checks']={'single_view_depth_nullspace':bool(np.linalg.matrix_rank(cam(0)[:2])==2),'dense_beats_single_3d':results['dense_2p5d']['3d_rmse']<results['single_2d']['3d_rmse'],'dense_beats_single_holdout':results['dense_2p5d']['holdout_75deg_projection_rmse']<results['single_2d']['holdout_75deg_projection_rmse'],'holdout_not_fit':75 not in results['dense_2p5d']['fit_angles']}
    assert all(results['checks'].values()),results
    return results
if __name__=='__main__': print(json.dumps(run(),indent=2))

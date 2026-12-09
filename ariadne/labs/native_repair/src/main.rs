use std::{env,fs};
type V=[f64;3]; type M=[[f64;3];3];
fn add(a:V,b:V)->V{[a[0]+b[0],a[1]+b[1],a[2]+b[2]]}
fn sub(a:V,b:V)->V{[a[0]-b[0],a[1]-b[1],a[2]-b[2]]}
fn scale(a:V,s:f64)->V{[a[0]*s,a[1]*s,a[2]*s]}
fn dot(a:V,b:V)->f64{(0..3).map(|i|a[i]*b[i]).sum()}
fn mv(a:M,b:V)->V{[dot(a[0],b),dot(a[1],b),dot(a[2],b)]}
fn ip(a:&[V],b:&[V])->f64{a.iter().zip(b).map(|(x,y)|dot(*x,*y)).sum()}
const I:M=[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]];
// Horn proper rotation: rest covariance times current, dominant eigenvector of symmetric quaternion matrix.
// Jacobi eigensolver rather than a power iteration that may select the wrong eigenvalue.
fn rotation(s:M)->M {
 let [[a,b,c],[d,e,f],[g,h,i]]=s;
 if s.iter().flatten().map(|x|x*x).sum::<f64>()<1e-24{return I}
 let mut k=[[a+e+i,f-h,g-c,b-d],[f-h,a-e-i,b+d,g+c],[g-c,b+d,-a+e-i,f+h],[b-d,g+c,f+h,-a-e+i]];
 let mut u=[[0.;4];4];for x in 0..4{u[x][x]=1.}
 for _ in 0..80{
  let(mut p,mut q)=(0,1);for x in 0..4{for y in x+1..4{if k[x][y].abs()>k[p][q].abs(){p=x;q=y;}}}
  if k[p][q].abs()<1e-13{break}
  let t=0.5*(2.*k[p][q]).atan2(k[q][q]-k[p][p]);let(c,s)=(t.cos(),t.sin());
  for j in 0..4{let(a,b)=(k[j][p],k[j][q]);k[j][p]=c*a-s*b;k[j][q]=s*a+c*b;}
  for j in 0..4{let(a,b)=(k[p][j],k[q][j]);k[p][j]=c*a-s*b;k[q][j]=s*a+c*b;}
  for j in 0..4{let(a,b)=(u[j][p],u[j][q]);u[j][p]=c*a-s*b;u[j][q]=s*a+c*b;}
 }
 let m=(0..4).max_by(|&a,&b|k[a][a].total_cmp(&k[b][b])).unwrap();
 let(w,x,y,z)=(u[0][m],u[1][m],u[2][m],u[3][m]);
 [[1.-2.*(y*y+z*z),2.*(x*y-z*w),2.*(x*z+y*w)],
  [2.*(x*y+z*w),1.-2.*(x*x+z*z),2.*(y*z-x*w)],
  [2.*(x*z-y*w),2.*(y*z+x*w),1.-2.*(x*x+y*y)]]
}
#[derive(Clone)]struct Obs{w:f64,rhs:f64,t:Vec<(usize,V)>}
struct Problem{rest:Vec<V>,edges:Vec<(usize,usize,f64)>,obs:Vec<Obs>,pins:Vec<bool>,lambda:f64,ridge:f64,cap:f64}
impl Problem{
 fn project(&self,x:&mut[V]){for(i,v)in x.iter_mut().enumerate(){if self.pins[i]{*v=[0.;3]}}}
 fn rot(&self,x:&[V])->Vec<M>{
  let n=x.len();let mut c=vec![[[0.;3];3];n];
  for &(i,j,w) in &self.edges{let p=sub(self.rest[i],self.rest[j]);let q=add(p,sub(x[i],x[j]));for a in 0..3{for b in 0..3{let v=w*p[a]*q[b];c[i][a][b]+=v;c[j][a][b]+=v;}}}
  c.into_iter().map(rotation).collect()
 }
 fn mat(&self,x:&[V])->Vec<V>{
  let mut y:Vec<V>=x.iter().map(|v|scale(*v,self.ridge)).collect();
  for &(i,j,w)in &self.edges{let v=scale(sub(x[i],x[j]),self.lambda*w);y[i]=add(y[i],v);y[j]=sub(y[j],v)}
  for o in &self.obs{let v=o.w*o.t.iter().map(|(i,a)|dot(x[*i],*a)).sum::<f64>();for &(i,a)in &o.t{y[i]=add(y[i],scale(a,v));}}
  self.project(&mut y);y
 }
 fn rhs(&self,r:&[M])->Vec<V>{
  let mut b=vec![[0.;3];self.rest.len()];
  for &(i,j,w)in &self.edges{
   let e=sub(self.rest[i],self.rest[j]);let d=scale(sub(scale(add(mv(r[i],e),mv(r[j],e)),0.5),e),self.lambda*w);
   b[i]=add(b[i],d);b[j]=sub(b[j],d)
  }
  for o in &self.obs{for &(i,a)in &o.t{b[i]=add(b[i],scale(a,o.w*o.rhs));}}
  self.project(&mut b);b
 }
 fn solve_linear(&self,b:&[V],x:&mut[V])->Result<(),String>{
  let mut diag=vec![[self.ridge;3];x.len()];
  for &(i,j,w)in &self.edges{for c in 0..3{diag[i][c]+=self.lambda*w;diag[j][c]+=self.lambda*w;}}
  for o in &self.obs{for &(i,a)in &o.t{for c in 0..3{diag[i][c]+=o.w*a[c]*a[c]}}}
  let ax=self.mat(x);let mut r:Vec<_>=b.iter().zip(ax).map(|(a,b)|sub(*a,b)).collect();
  let norm=ip(b,b).sqrt().max(1e-12);
  let pre=|r:&[V]|->Vec<V>{r.iter().zip(&diag).map(|(a,b)|[a[0]/b[0],a[1]/b[1],a[2]/b[2]]).collect()};
  let mut z=pre(&r);let mut p=z.clone();let mut rz=ip(&r,&z);
  for _ in 0..2000{
   if ip(&r,&r).sqrt()/norm<1e-8{return Ok(())}
   let ap=self.mat(&p);let den=ip(&p,&ap);if !den.is_finite()||den<=0.{return Err("PCG SPD failure".into())}
   let a=rz/den;for i in 0..x.len(){x[i]=add(x[i],scale(p[i],a));r[i]=sub(r[i],scale(ap[i],a))}
   z=pre(&r);let n=ip(&r,&z);let beta=n/rz;for i in 0..p.len(){p[i]=add(z[i],scale(p[i],beta))}rz=n;
  }Err("PCG failed to converge".into())
 }
 fn loss(&self,x:&[V])->f64{self.obs.iter().map(|o|o.w*(o.t.iter().map(|(i,a)|dot(x[*i],*a)).sum::<f64>()-o.rhs).powi(2)).sum()}
 fn energy(&self,x:&[V])->f64{
  let r=self.rot(x);self.loss(x)+self.ridge*ip(x,x)+self.lambda*self.edges.iter().map(|&(i,j,w)|{
   let e=sub(self.rest[i],self.rest[j]);let y=add(e,sub(x[i],x[j]));let a=sub(y,mv(r[i],e));let b=sub(y,mv(r[j],e));0.5*w*(dot(a,a)+dot(b,b))
  }).sum::<f64>()
 }
 fn solve(&self)->Result<(Vec<V>,Vec<f64>),String>{
  let mut x=vec![[0.;3];self.rest.len()];let mut hist=vec![self.energy(&x)];
  for _ in 0..15{let rot=self.rot(&x);let b=self.rhs(&rot);let mut y=x.clone();self.solve_linear(&b,&mut y)?;
   let m=y.iter().map(|v|dot(*v,*v).sqrt()).fold(0.,f64::max);if m>self.cap{for a in &mut y{*a=scale(*a,self.cap/m)}}
   self.project(&mut y);
   let mut accepted=false;for k in 0..12{let a=0.5f64.powi(k);let z:Vec<_>=x.iter().zip(&y).map(|(x,y)|add(*x,scale(sub(*y,*x),a))).collect();let en=self.energy(&z);
    if en.is_finite()&&en<=*hist.last().unwrap()+1e-10{let change=hist.last().unwrap()-en;x=z;hist.push(en);accepted=true;if change.abs()<1e-8{return Ok((x,hist))}break}}
   if !accepted{break}
  }
  if x.iter().flatten().any(|v|!v.is_finite()){return Err("nonfinite result".into())}Ok((x,hist))
 }
}
fn parse(s:&str)->Result<Problem,String>{
 let mut t=s.split_whitespace();fn read<T:std::str::FromStr>(t:&mut std::str::SplitWhitespace)->Result<T,String>{t.next().ok_or("truncated")?.parse().map_err(|_|"bad token".into())}
 let(n,ne,no):(usize,usize,usize)=(read(&mut t)?,read(&mut t)?,read(&mut t)?);let(lambda,ridge,cap):(f64,f64,f64)=(read(&mut t)?,read(&mut t)?,read(&mut t)?);
 if n==0||n>2_000_000||ne>10_000_000||no==0||no>1_000_000||![lambda,ridge,cap].iter().all(|x|x.is_finite()&&*x>0.){return Err("bad header".into())}
 let mut rest=Vec::with_capacity(n);let mut pins=Vec::with_capacity(n);
 for _ in 0..n{let v:V=[read(&mut t)?,read(&mut t)?,read(&mut t)?];let p:u8=read(&mut t)?;if !v.iter().all(|x|x.is_finite())||p>1{return Err("bad vertex".into())}rest.push(v);pins.push(p==1);}
 let mut edges=Vec::with_capacity(ne);
 for _ in 0..ne{let(i,j,w):(usize,usize,f64)=(read(&mut t)?,read(&mut t)?,read(&mut t)?);if i>=n||j>=n||i==j||!w.is_finite()||w<=0.{return Err("bad edge".into())}edges.push((i,j,w))}
 let mut obs=Vec::with_capacity(no);
 for _ in 0..no{let(w,rhs,k):(f64,f64,usize)=(read(&mut t)?,read(&mut t)?,read(&mut t)?);if !w.is_finite()||w<=0.||!rhs.is_finite()||k==0||k>3{return Err("bad observation".into())}let mut terms=Vec::new();for _ in 0..k{let i:usize=read(&mut t)?;let a:V=[read(&mut t)?,read(&mut t)?,read(&mut t)?];if i>=n||!a.iter().all(|x|x.is_finite()){return Err("bad coefficient".into())}terms.push((i,a))}obs.push(Obs{w,rhs,t:terms})}
 if t.next().is_some(){return Err("trailing data".into())}
 Ok(Problem{rest,edges,obs,pins,lambda,ridge,cap})
}
fn run()->Result<(),String>{let args:Vec<_>=env::args().collect();if args.len()!=3{return Err("usage: ariadne_arap problem.txt delta.txt".into())}
 let p=parse(&fs::read_to_string(&args[1]).map_err(|e|e.to_string())?)?;let(x,h)=p.solve()?;let zero=vec![[0.;3];x.len()];let b=p.loss(&zero);let a=p.loss(&x);
 if !(b>0.&&a<b&&h.last().unwrap()<&h[0]){return Err("no objective and observation gain".into())}
 let mut s=format!("{}\n",x.len());for v in x{s+=&format!("{:.12} {:.12} {:.12}\n",v[0],v[1],v[2])}fs::write(&args[2],s).map_err(|e|e.to_string())?;println!("energy_history={h:?} observation_before={b} observation_after={a}");Ok(())}
fn main(){if let Err(e)=run(){eprintln!("{e}");std::process::exit(1)}}
#[cfg(test)]mod tests{use super::*;
 #[test]fn horn_rotation(){let r=[[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]];let mut s=[[0.;3];3];for p in I{let q=mv(r,p);for a in 0..3{for b in 0..3{s[a][b]+=p[a]*q[b]}}}let q=rotation(s);for a in 0..3{for b in 0..3{assert!((q[a][b]-r[a][b]).abs()<1e-8)}}}
 #[test]fn pinned_multiview(){let p=Problem{rest:vec![[0.,0.,0.],[10.,0.,0.],[0.,10.,0.],[0.,0.,10.]],edges:vec![(0,1,1.),(0,2,1.),(0,3,1.),(1,2,1.),(1,3,1.),(2,3,1.)],obs:vec![Obs{w:20.,rhs:2.,t:vec![(1,[1.,0.,0.])]},Obs{w:20.,rhs:1.,t:vec![(1,[0.,0.,1.])]}],pins:vec![true,false,true,false],lambda:1.,ridge:0.01,cap:4.};let(x,h)=p.solve().unwrap();assert_eq!(x[0],[0.;3]);assert_eq!(x[2],[0.;3]);assert!(h.last().unwrap()<&h[0]);assert!(p.loss(&x)<0.2*p.loss(&vec![[0.;3];4]));}
 #[test]fn malformed(){assert!(parse("1 0 1 1 0 1").is_err())}
}

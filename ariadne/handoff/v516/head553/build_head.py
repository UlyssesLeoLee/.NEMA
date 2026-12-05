"""Independent head lab: real CC0 topology, no character integration claims."""
import math,struct,json,hashlib,sys,zlib,itertools
from pathlib import Path
from collections import Counter
root=Path(__file__).parent;out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
src=root/'independent_female_head.obj';v=[];f=[]
for line in src.read_text().splitlines():
 p=line.split()
 if not p:continue
 if p[0]=='v':v.append(tuple(float(x)*.1 for x in p[1:]))
 if p[0]=='f':f.append(tuple(int(x)-1 for x in p[1:]))
assert len(v)==4382 and len(f)==8712
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):return tuple(x/max(1e-20,math.sqrt(dot(a,a))) for x in a)
def normals(v):
 n=[[0.,0.,0.] for _ in v]
 for i,j,k in f:
  d=cross(sub(v[j],v[i]),sub(v[k],v[i]))
  for s in (i,j,k):
   for c in range(3):n[s][c]+=d[c]
 return [unit(x) for x in n]
def export(v,name):
 n=normals(v);chunks=[struct.pack('<%df'%(3*len(v)),*(x for p in v for x in p)),struct.pack('<%df'%(3*len(v)),*(x for p in n for x in p)),struct.pack('<%dI'%(3*len(f)),*(x for p in f for x in p))]
 offsets=[0,len(chunks[0]),len(chunks[0])+len(chunks[1])];b=b''.join(chunks)
 j={'asset':{'version':'2.0','generator':'Ariadne independent head lab'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':'Independent neutral female head and neck'}],'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':0}]}],'materials':[{'pbrMetallicRoughness':{'baseColorFactor':[.58,.44,.38,1],'metallicFactor':0,'roughnessFactor':.7},'doubleSided':True}],'buffers':[{'byteLength':len(b)}],'bufferViews':[{'buffer':0,'byteOffset':o,'byteLength':len(c),'target':34963 if i==2 else 34962} for i,(o,c) in enumerate(zip(offsets,chunks))],'accessors':[{'bufferView':0,'componentType':5126,'count':len(v),'type':'VEC3','min':[min(p[k] for p in v) for k in range(3)],'max':[max(p[k] for p in v) for k in range(3)]},{'bufferView':1,'componentType':5126,'count':len(v),'type':'VEC3'},{'bufferView':2,'componentType':5125,'count':len(f)*3,'type':'SCALAR'}]}
 s=json.dumps(j,separators=(',',':')).encode();s+=b' '*((-len(s))%4);p=out/name;p.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(s)+len(b),len(s),0x4e4f534a)+s+struct.pack('<II',len(b),0x004e4942)+b);return {'file':name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
def png(path,size,im):
 def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
 raw=b''.join(b'\0'+bytes(im[y*size*3:(y+1)*size*3]) for y in range(size));path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b''))
def render(v,n,di,path,size=320):
 d=unit(di);up=(0,1,0) if abs(d[1])<.99 else (0,0,1);r=unit(cross(up,d));u=cross(d,r);center=(0,.658,.055);scale=size/.32
 p=[(dot(sub(a,center),r)*scale+size/2,-dot(sub(a,center),u)*scale+size/2,dot(sub(a,center),d)) for a in v]
 shade=[.32+.68*max(0,dot(a,unit(tuple(.35*r[k]+.45*u[k]+.82*d[k] for k in range(3))))) for a in n]
 depth=[-1e9]*(size*size);im=bytearray([32]*(size*size*3))
 for i,j,k in f:
  a,b,c=p[i],p[j],p[k];den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
  if abs(den)<1e-10:continue
  for yy in range(max(0,int(min(a[1],b[1],c[1]))),min(size-1,int(max(a[1],b[1],c[1]))+1)+1):
   for xx in range(max(0,int(min(a[0],b[0],c[0]))),min(size-1,int(max(a[0],b[0],c[0]))+1)+1):
    w=((b[1]-c[1])*(xx+.5-c[0])+(c[0]-b[0])*(yy+.5-c[1]))/den;q=((c[1]-a[1])*(xx+.5-c[0])+(a[0]-c[0])*(yy+.5-c[1]))/den;t=1-w-q
    if min(w,q,t)<0:continue
    z=w*a[2]+q*b[2]+t*c[2];idx=yy*size+xx
    if z>depth[idx]:
     depth[idx]=z;s=w*shade[i]+q*shade[j]+t*shade[k];g=int(205*s);im[3*idx:3*idx+3]=bytes([g,g,g])
 png(path,size,im)
edges=Counter(tuple(sorted((p[i],p[(i+1)%3]))) for p in f for i in range(3));deg=sum(dot(cross(sub(v[j],v[i]),sub(v[k],v[i])),cross(sub(v[j],v[i]),sub(v[k],v[i])))<1e-24 for i,j,k in f)
asset=export(v,'V553_Independent_Head_Neck.glb');n=normals(v);dirs=[d for d in itertools.product((-1,0,1),repeat=3) if any(d)];(out/'views').mkdir(exist_ok=True)
for i,d in enumerate(dirs):render(v,n,d,out/'views'/f'C{i+1:02}.png')
report={'status':'INDEPENDENT_HEAD_TOPOLOGY_EXPORTED_NOT_ART_APPROVED','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_blobs':['d26635e9326e3cca30778fd7b9c00062b03cce09','9d1f0cbeedc9a6a51abe33f1ebb5fa7c5a7edbf1'],'vertices':len(v),'triangles':len(f),'degenerate_faces':deg,'boundary_edges':sum(c==1 for c in edges.values()),'nonmanifold_edges':sum(c>2 for c in edges.values()),'views':dirs,'asset':asset,'character_integration':'NOT_RUN','source_v552':'Not transferred to worker','expressions':'NOT_TRANSFERRED','formal_react_credit':0,'release_allowed':False,'B00_CAPABILITY':'BLOCKED_PENDING_ART_AND_INTEGRATION'}
(out/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

import json, struct, tempfile, unittest
from pathlib import Path
import numpy as np
from scripts.ariadne_integrated_regression import GLB,audit,oral_ablation,sha

def fixture(path, invalid=False):
    blocks=[];views=[];acc=[]
    def add(a,component,typ):
        a=np.asarray(a); b=a.tobytes(); off=sum(map(len,blocks));blocks.append(b+b' '*((-len(b))%4))
        views.append({'buffer':0,'byteOffset':off,'byteLength':len(b)})
        acc.append({'bufferView':len(views)-1,'componentType':component,'count':len(a),'type':typ});return len(acc)-1
    v=add(np.array([[0,0,0],[1,0,0],[0,1,0]],dtype='<f4'),5126,'VEC3')
    n=add(np.array([[0,0,1]]*3,dtype='<f4'),5126,'VEC3')
    j=add(np.zeros((3,4),dtype='<u2'),5123,'VEC4')
    w0=add(np.array([[.4,0,0,0]]*3,dtype='<f4'),5126,'VEC4')
    w1=add(np.array([[.3,0,0,0]]*3,dtype='<f4'),5126,'VEC4')
    w2=add(np.array([[.2 if invalid else .3,0,0,0]]*3,dtype='<f4'),5126,'VEC4')
    i=add(np.array([0,1,2],dtype='<u2'),5123,'SCALAR')
    bin=b''.join(blocks)
    d={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0,1]}],
       'nodes':[{'name':'body','mesh':0,'skin':0},{'name':'joint'}],
       'skins':[{'joints':[1]}],'meshes':[{'primitives':[{'attributes':{'POSITION':v,'NORMAL':n,'JOINTS_0':j,'JOINTS_1':j,'JOINTS_2':j,'WEIGHTS_0':w0,'WEIGHTS_1':w1,'WEIGHTS_2':w2},'indices':i}]}],
       'buffers':[{'byteLength':len(bin)}],'bufferViews':views,'accessors':acc}
    s=json.dumps(d).encode();s+=b' '*((-len(s))%4)
    path.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(s)+len(bin),len(s),0x4e4f534a)+s+struct.pack('<II',len(bin),0x004e4942)+bin)

class TestRegression(unittest.TestCase):
    def test_all_twelve_influences(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'f.glb';fixture(p);a=audit(GLB(p));self.assertEqual(a['structural_status'],'PASS');self.assertLess(a['stats']['max_weight_sum_error'],1e-6)
    def test_reject_combined_invalid_weights(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'f.glb';fixture(p,True);self.assertEqual(audit(GLB(p))['structural_status'],'FAIL')
    def test_unknown_source_never_mutates(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'f.glb';fixture(p);before=sha(p);r=oral_ablation(GLB(p),before,Path(t));self.assertEqual(r['status'],'NOT_APPLICABLE');self.assertEqual(sha(p),before)
    def test_reopen_and_preserve_payload(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'f.glb';q=Path(t)/'copy.glb';fixture(p);a=GLB(p);a.export(q);b=GLB(q);self.assertEqual(a.mm[a.bin:],b.mm[b.bin:]);self.assertEqual(audit(b)['structural_status'],'PASS')
            with self.assertRaises(ValueError):a.export(p)
if __name__=='__main__':unittest.main()

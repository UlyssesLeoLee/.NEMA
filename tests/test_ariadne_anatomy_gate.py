import unittest,tempfile
from pathlib import Path
try: from scripts.ariadne_anatomy_gate import decide,digest,REGIONS,CHECKS
except ModuleNotFoundError: from ariadne_anatomy_gate import decide,digest,REGIONS,CHECKS

class AnatomyGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.n={'status':'NUMERIC_CHECKS_PASS_ONLY','source_sha256':'a'*64,'body_node':235}
        self.review={'source_sha256':'a'*64,'body_node':235,'reviewer':'synthetic test fixture only','pose':'neutral_anatomy','regions':{}}
        for r in REGIONS:
            evidence=[]
            for kind in ('front','side','threequarter','held_out','geometry_report'):
                file=self.root/f'{r}_{kind}.fixture';file.write_text(f'synthetic test {r} {kind}')
                evidence.append({'kind':kind,'path':file.name,'sha256':digest(file)})
            self.review['regions'][r]={'checks':{c:'PASS' for c in CHECKS},'evidence':evidence}
    def test_missing_review(self):self.assertFalse(decide(self.n)['pose_allowed'])
    def test_wrong_source(self):
        self.review['source_sha256']='b'*64;self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
    def test_wrong_body(self):
        self.review['body_node']=0;self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
    def test_one_region_missing(self):
        del self.review['regions']['oral_region'];self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
    def test_one_check_failed(self):
        self.review['regions']['eyes']['checks']['surface_continuity']='FAIL';self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
    def test_evidence_modified(self):
        p=self.root/'face_front.fixture';p.write_text('tampered');self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
    def test_bad_geometry_cannot_be_overridden(self):
        self.n['status']='BLOCK';self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
    def test_full_attestation_only_unlocks_pose(self):
        a=decide(self.n,self.review,self.root);self.assertTrue(a['pose_allowed']);self.assertFalse(a['motion_allowed']);self.assertFalse(a['cloth_hair_accessory_allowed']);self.assertEqual(a['artistic_acceptance'],'NOT_ACCEPTED')
    def test_non_neutral_review(self):
        self.review['pose']='runway';self.assertFalse(decide(self.n,self.review,self.root)['pose_allowed'])
if __name__=='__main__':unittest.main()

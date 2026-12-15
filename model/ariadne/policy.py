"""Anti-coupling policy checks. These tests are not model reconstruction."""
import argparse, json, os, pathlib, re, sys, unittest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent
C = yaml.safe_load((ROOT / 'active.yaml').read_text())

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def validate_contract(c):
    a = c['authority']
    require(a['user_and_approved_art'] == 'primary', 'Art authority changed')
    require(a['historical_replay'] == 'not_active_authority', 'Historical replay hijacks active policy')
    require(a['fixed_solver'] == 'prohibited_as_authority', 'Fixed solver authority')
    require(a['fixed_displacement_as_acceptance'] == 'prohibited', 'Fixed magnitude authority')
    require(a['old_topology'] == 'replaceable', 'Old topology authority')
    require(re.fullmatch('[a-f0-9]{64}', c['baseline']['sha256']), 'Unpinned source')
    require(c['historical_replay']['cannot_select_future_methods'] is True, 'Replay may constrain future methods')
    m = c['method_policy']
    require(m['candidate_geometry_can_change_within_track'] and m['changed_geometry_requires_physical_checks'], 'Geometry lock or missing physics')
    require(m['garment_failure_does_not_invalidate_isolated_body_trial'] and m['garment_failure_blocks_integration'], 'Garment/body coupling')
    require(m['independent_art_and_physics_gates'] and m['do_not_reduce_art_target_to_fit_old_topology'], 'Acceptance coupling')
    require(c['release']['approved'] is False, 'Unapproved release')
    for t in c['tracks'].values():
        require('required_evidence' in t and len(t['required_evidence']) > 0, 'Missing evidence')
        require(not {'body_target_mm_min','body_target_mm_max','preserve_geometry'} & t.keys(), 'Historical experiment constraint in active policy')

def classify(e):
    # Evidence for an individual candidate is independent of displacement magnitude.
    # A rejected candidate cannot become accepted just because numeric scores improve.
    if e.get('art_review') == 'FAIL':
        return 'REJECTED'
    if e.get('physics') == 'FAIL' or e.get('outside_track_regression') == 'FAIL':
        return 'REJECTED'
    if e.get('physics') != 'PASS' or e.get('outside_track_regression') != 'PASS':
        return 'DIAGNOSTIC_INCOMPLETE'
    if e.get('art_review') != 'PASS' or not e.get('reference_evidence_complete'):
        return 'DIAGNOSTIC_INCOMPLETE'
    if e.get('dependencies_ready') is not True:
        return 'LOCAL_ACCEPTED_INTEGRATION_BLOCKED'
    return 'TRACK_ACCEPTED_NOT_RELEASE'

class Tests(unittest.TestCase):
    def test_contract(self):
        validate_contract(C)
    def test_numeric_success_visual_failure(self):
        self.assertEqual(classify(dict(physics='PASS', outside_track_regression='PASS', art_review='FAIL', mean_delta_L_star=-5.63)), 'REJECTED')
    def test_displacement_not_authority(self):
        e=dict(physics='PASS',outside_track_regression='PASS',art_review='PASS',reference_evidence_complete=True,dependencies_ready=True)
        for mm in (0.5, 8.9, 18.0):
            self.assertEqual(classify(dict(e,max_delta_mm=mm)), 'TRACK_ACCEPTED_NOT_RELEASE')
    def test_garment_block_is_not_body_rejection(self):
        self.assertEqual(classify(dict(physics='PASS',outside_track_regression='PASS',art_review='PASS',reference_evidence_complete=True,dependencies_ready=False)), 'LOCAL_ACCEPTED_INTEGRATION_BLOCKED')
    def test_sampled_only_not_full_physics(self):
        self.assertEqual(classify(dict(physics='NOT_RUN',outside_track_regression='PASS',art_review='PASS',reference_evidence_complete=True,dependencies_ready=True)), 'DIAGNOSTIC_INCOMPLETE')
    def test_art_not_implicitly_accepted(self):
        self.assertEqual(classify(dict(physics='PASS',outside_track_regression='PASS',art_review='PENDING',reference_evidence_complete=True,dependencies_ready=True)), 'DIAGNOSTIC_INCOMPLETE')
    def test_old_constraints_rejected(self):
        import copy
        bad=copy.deepcopy(C)
        bad['tracks']['torso_anatomy']['body_target_mm_min']=8.8
        with self.assertRaises(ValueError): validate_contract(bad)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--readiness', action='store_true')
    ap.add_argument('--report', type=pathlib.Path, default=pathlib.Path('ci-report/active_status.json'))
    a=ap.parse_args()
    validate_contract(C)
    if not a.readiness:
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
        return 0 if result.wasSuccessful() else 1
    blockers=[]
    if not os.environ.get('ARIADNE_V1091_REBUILD_CONFIG'):
        blockers.append('PRIVATE_SOURCE_ACCESS_MISSING')
    if C['execution']['full_current_solver'] != 'IMPLEMENTED':
        blockers.append('INDEPENDENT_STRUCTURAL_SOLVER_NOT_IMPLEMENTED')
    # Readiness is not execution. Do not allow a green result to represent a full rebuild.
    s={'status':'BLOCKED' if blockers else 'READY_NOT_RUN','blockers':blockers,'full_rebuild':'NOT_RUN','art_acceptance':'NOT_ACCEPTED','release_approved':False}
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(s,indent=2))
    print(json.dumps(s))
    return 1 if blockers else 0

if __name__=='__main__':
    sys.exit(main())

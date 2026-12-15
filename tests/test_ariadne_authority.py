#!/usr/bin/env python3
"""Policy regression tests; no model/visual acceptance is asserted."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ariadne_authority import ACTIVE, REGISTRY, IntegrityError, StrictLoader, load_active, verify_model

class AuthorityTests(unittest.TestCase):
    def test_current_contract(self):
        c = load_active()
        self.assertEqual(c["version"], "V1039_SCOPED_DEVELOPMENT")
        self.assertEqual(c["current_execution_evidence"]["release"], "BLOCKED")

    def test_old_authority_rejected(self):
        with self.assertRaises(IntegrityError):
            load_active(requested="model/V850/Ariadne_V850_Complete_Authority.yaml")

    def test_duplicate_key(self):
        with self.assertRaises(IntegrityError):
            yaml.load("source: a\nsource: b\n", Loader=StrictLoader)

    def test_implicit_inheritance(self):
        with self.assertRaises(IntegrityError):
            yaml.load("base: &b {x: 1}\nnext: {<<: *b}\n", Loader=StrictLoader)

    def test_missing_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(IntegrityError):
                verify_model(Path(td) / "missing.glb", load_active()["baseline"])

    def test_wrong_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wrong.glb"
            p.write_bytes(b"not a model")
            with self.assertRaises(IntegrityError):
                verify_model(p, load_active()["baseline"])

    def test_unregistered_contract(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / REGISTRY).parent.mkdir(parents=True)
            (root / REGISTRY).write_text(json.dumps({"active": "model/old.yaml"}))
            with self.assertRaises(IntegrityError):
                load_active(root=root)

if __name__ == "__main__":
    unittest.main(verbosity=2)

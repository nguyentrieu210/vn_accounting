"""Test thuan Python cho setup/audit_trail.py — khong can site Frappe."""

import importlib.util
import os
import sys
import types
import unittest

MODULE_PATH = os.path.join(
    os.path.dirname(__file__), "..", "setup", "audit_trail.py"
)


def load_module():
    # stub frappe de import khong can bench
    if "frappe" not in sys.modules:
        stub = types.ModuleType("frappe")
        stub.db = types.SimpleNamespace(
            exists=lambda *a, **k: None, set_value=lambda *a, **k: None
        )
        stub.make_property_setter = lambda *a, **k: None
        stub.clear_cache = lambda *a, **k: None
        sys.modules["frappe"] = stub
    spec = importlib.util.spec_from_file_location(
        "audit_trail", os.path.abspath(MODULE_PATH)
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestAuditTrailSetup(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()

    def test_import_ok(self):
        self.assertTrue(callable(self.mod.enable_audit_trail))
        self.assertTrue(callable(self.mod.get_audit_trail_report_note))

    def test_no_duplicates(self):
        dts = self.mod.AUDIT_DOCTYPES
        self.assertEqual(len(dts), len(set(dts)))

    def test_all_strings(self):
        for dt in self.mod.AUDIT_DOCTYPES:
            self.assertIsInstance(dt, str)
            self.assertTrue(dt.strip())

    def test_note_returns_text(self):
        self.assertIn("Version", self.mod.get_audit_trail_report_note())


if __name__ == "__main__":
    unittest.main()

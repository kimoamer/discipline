import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
f = types.ModuleType("frappe")
f._ = lambda s: s
f.throw = Mock(side_effect=ValueError("scope rejected"))
f.has_permission = Mock()
f.db = types.SimpleNamespace(get_value=Mock())
sys.modules["frappe"] = f
spec = importlib.util.spec_from_file_location("scope", ROOT / "case_scope.py")
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)
u = types.ModuleType("frappe.utils")
u.flt = lambda v: float(v or 0)
sys.modules["frappe.utils"] = u
spec = importlib.util.spec_from_file_location("report", ROOT / "discipline/report/disciplinary_consistency/disciplinary_consistency.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class CaseScope(unittest.TestCase):
    def setUp(self):
        f.db.get_value.side_effect = lambda dt, emp, field: {"A": "C1", "B": "C1", "X": "C2"}.get(emp)
        f.has_permission.reset_mock()
        self.doc = Mock()
        self.doc.employee = "A"
        self.doc.get.return_value = "C1"

    def test_same_company(self):
        self.assertEqual(scope.scope_case(self.doc, "A", "B"), "C1")
        self.assertEqual(self.doc.company, "C1")
        self.assertEqual(f.has_permission.call_count, 4)

    def test_cross_company_rejected(self):
        with self.assertRaises(ValueError):
            scope.scope_case(self.doc, "A", "X")

    def test_filer_is_not_investigation_subject(self):
        grievance = types.SimpleNamespace(employee="A", against_employee="B")
        self.assertEqual(scope.grievance_subject(grievance), "B")
        grievance.against_employee = None
        self.assertEqual(scope.grievance_subject(grievance), "A")

    def test_wrong_reference_rejected(self):
        self.doc.company = "C1"
        ref = Mock()
        ref.get.return_value = "C2"
        with self.assertRaises(ValueError):
            scope.check_reference(self.doc, ref, "A")

    def test_reference_read_permission(self):
        f.get_doc = Mock()
        scope.read_reference("Disciplinary Incident", "I")
        f.get_doc.return_value.check_permission.assert_called_once_with("read")

    def test_report_uses_permission_aware_list(self):
        f.get_list = Mock(return_value=[{"final_days_deducted": 2, "recommended_days_deducted": 1}])
        rows = report.get_data({"company": "C1", "from_date": "2026-11-01"})
        self.assertEqual(rows[0]["difference"], 1)
        self.assertIn(["company", "=", "C1"], f.get_list.call_args.kwargs["filters"])
        self.assertIn(["docstatus", "=", 1], f.get_list.call_args.kwargs["filters"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

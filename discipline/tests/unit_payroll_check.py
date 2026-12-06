import ast
import datetime as dt
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, Mock

ROOT = Path(__file__).resolve().parents[1]
f = types.ModuleType("frappe")
f._ = lambda s: s
u = types.ModuleType("frappe.utils")
u.flt = lambda v, p=None: round(float(v or 0), p) if p is not None else float(v or 0)
u.getdate = lambda v: v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v)[:10])
sys.modules.update({"frappe": f, "frappe.utils": u})
spec = importlib.util.spec_from_file_location("payroll", ROOT / "payroll.py")
payroll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(payroll)


class Checks(unittest.TestCase):
    def setUp(self):
        self.inc = MagicMock(doctype="Disciplinary Incident", employee="E", company="A",
                             final_days_deducted=1, final_salary_component="Fine",
                             payroll_period=None, incident_date="2026-11-23")
        self.inc.name = "INC"
        f.db = MagicMock()
        f.db.exists.side_effect = lambda dt, *args: dt == "DocType"
        f.db.get_value.side_effect = ["Deduction", types.SimpleNamespace(base=9000, name="SSA")]
        f.get_installed_apps = Mock(return_value=["hrms"])
        f.get_single = Mock(return_value=types.SimpleNamespace(
            require_payroll_period_selection=0, deduction_days_divisor=30))
        f.get_all = Mock(return_value=[])
        f.db.get_values.return_value = []
        f.get_doc = Mock()
        f.throw = Mock(side_effect=ValueError("rejected"))

    def test_effective_assignment_and_configurable_divisor(self):
        f.get_single.return_value.deduction_days_divisor = 26
        self.assertEqual(payroll.validate_deduction(self.inc), 346.15)
        args, kwargs = f.db.get_value.call_args
        self.assertEqual(args[1]["from_date"], ["<=", dt.date(2026, 11, 23)])
        self.assertEqual(args[1]["company"], "A")

    def test_closed_payroll_blocks(self):
        f.db.exists.side_effect = lambda dt, *args: dt in ("DocType", "Salary Slip")
        with self.assertRaises(ValueError):
            payroll.validate_deduction(self.inc)

    def test_attendance_overlap_blocks(self):
        f.db.exists.side_effect = lambda dt, *args: dt in ("DocType", "Attendance Penalty Record")
        with self.assertRaises(ValueError):
            payroll.validate_deduction(self.inc)

    def booking_setup(self):
        f.db.get_value.side_effect = [
            types.SimpleNamespace(name="E", company="A"),
            "Deduction", None, None, None,
            types.SimpleNamespace(base=9000, name="SSA"),
        ]

    def test_booking_failure_is_not_swallowed(self):
        self.booking_setup()
        f.get_doc.return_value.submit.side_effect = RuntimeError("submit")
        with self.assertRaisesRegex(RuntimeError, "submit"):
            payroll.book_deduction(self.inc)
        self.inc.db_set.assert_not_called()

    def test_booked_entry_uses_native_additional_salary_without_overwrite(self):
        self.booking_setup()
        payroll.book_deduction(self.inc)
        payload = f.get_doc.call_args.args[0]
        self.assertEqual(payload["amount"], 300)
        self.assertEqual(payload["overwrite_salary_structure_amount"], 0)
        self.assertEqual(payload["ref_docname"], "INC")
        f.get_doc.return_value.submit.assert_called_once()

    def test_lock_rejects_changed_company(self):
        f.db.get_value.side_effect = None
        f.db.get_value.return_value = types.SimpleNamespace(name="E", company="B")
        with self.assertRaises(ValueError):
            payroll.book_deduction(self.inc)
        f.db.get_values.assert_not_called()
        f.get_doc.assert_not_called()

    def test_locked_booking_checks_current_payroll(self):
        f.db.get_value.side_effect = [types.SimpleNamespace(name="E", company="A"), "Deduction", "SAL"]
        with self.assertRaises(ValueError):
            payroll.book_deduction(self.inc)
        self.assertTrue(f.db.get_value.call_args.kwargs["for_update"])
        f.get_doc.assert_not_called()

    def test_optional_monthly_limit_checks_other_approved_decisions(self):
        f.get_single.return_value.max_disciplinary_days_per_month = 2
        f.db.get_values.return_value = [types.SimpleNamespace(final_days_deducted=1.5)]
        with self.assertRaises(ValueError):
            payroll.validate_monthly_cap(self.inc, for_update=True)
        filters = f.db.get_values.call_args.args[1]
        self.assertEqual(filters["company"], "A")
        self.assertEqual(filters["name"], ["!=", "INC"])
        self.assertEqual(filters["incident_date"][1], [dt.date(2026, 11, 1), dt.date(2026, 11, 30)])
        self.assertTrue(f.db.get_values.call_args.kwargs["for_update"])

    def test_monthly_limit_exact_and_disabled(self):
        f.get_single.return_value.max_disciplinary_days_per_month = 2
        f.db.get_values.return_value = [types.SimpleNamespace(final_days_deducted=1)]
        payroll.validate_monthly_cap(self.inc, for_update=True)
        f.db.get_values.reset_mock()
        f.get_single.return_value.max_disciplinary_days_per_month = 0
        payroll.validate_monthly_cap(self.inc)
        f.db.get_values.assert_not_called()

    def test_zero_final_decision_not_replaced(self):
        p = ROOT / "discipline/doctype/disciplinary_incident/disciplinary_incident.py"
        node = ast.parse(p.read_text())
        self.assertFalse(any(isinstance(n, ast.Attribute) and n.attr == "final_days_deducted"
                             and isinstance(n.ctx, ast.Store) for n in ast.walk(node)))


if __name__ == "__main__":
    unittest.main(verbosity=2)

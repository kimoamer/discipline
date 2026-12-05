"""One financial effect per submitted disciplinary decision.

Attendance policy remains HRIS-owned. Overlap requires explicit HR resolution;
this service does not reclassify an attendance event as a behavioral offence.
"""
import frappe
from frappe import _
from frappe.utils import flt, getdate


def require_open_payroll(employee, day):
    if "hris" in frappe.get_installed_apps():
        from hris.ipayroll.attendance_guard import require_open_period
        require_open_period(employee, day)
    # Additional Salary is consumed by the payroll dates, even when HRIS
    # attendance coverage differs from the payroll calendar.
    if frappe.db.exists("Salary Slip", {
        "employee": employee, "docstatus": 1,
        "start_date": ["<=", day], "end_date": [">=", day],
    }):
        frappe.throw(_("Payroll is already submitted. Correct through the payroll adjustment process."))


def validate_deduction(incident):
    if not frappe.db.exists("DocType", "Additional Salary"):
        frappe.throw(_("HRMS payroll is required for an automatic deduction."))
    settings = frappe.get_single("Discipline Settings")
    days = flt(incident.final_days_deducted)
    if days <= 0:
        frappe.throw(_("A financial deduction must have positive days."))
    if not incident.final_salary_component:
        frappe.throw(_("Select a deduction Salary Component."))
    if frappe.db.get_value("Salary Component", incident.final_salary_component, "type") != "Deduction":
        frappe.throw(_("The selected Salary Component must be a deduction."))
    if settings.require_payroll_period_selection and not incident.payroll_period:
        frappe.throw(_("Select a Payroll Period."))
    day = getdate(incident.incident_date)
    if incident.payroll_period:
        period = frappe.get_doc("Payroll Period", incident.payroll_period)
        if period.company != incident.company or not getdate(period.start_date) <= day <= getdate(period.end_date):
            frappe.throw(_("Payroll Period must cover the incident date and company."))
    require_open_payroll(incident.employee, day)
    if frappe.db.exists("DocType", "Attendance Penalty Record") and frappe.db.exists(
        "Attendance Penalty Record", {
            "employee": incident.employee, "penalty_date": day,
            "status": ["in", ["Pending", "Applied"]], "penalty_days": [">", 0],
        }
    ):
        frappe.throw(_("Attendance already has a financial penalty on this date. HR must reconcile the two decisions before booking."))
    if frappe.db.exists("DocType", "Attendance") and frappe.db.exists("Attendance", {
        "employee": incident.employee, "attendance_date": day, "docstatus": 1, "status": "Absent",
    }):
        frappe.throw(_("Absence may already reduce payroll. Review the attendance effect before booking a disciplinary deduction."))
    assignment = frappe.db.get_value("Salary Structure Assignment", {
        "employee": incident.employee, "company": incident.company, "docstatus": 1,
        "from_date": ["<=", day],
    }, ["base", "name"], as_dict=True, order_by="from_date desc")
    divisor = flt(settings.deduction_days_divisor)
    if not assignment or flt(assignment.base) <= 0:
        frappe.throw(_("No positive effective salary assignment exists on the incident date."))
    if divisor <= 0:
        frappe.throw(_("Configure a positive daily deduction divisor in Discipline Settings."))
    amount = flt(flt(assignment.base) / divisor * days, 2)
    if amount <= 0:
        frappe.throw(_("Calculated deduction is zero. Review the salary basis."))
    return amount


def book_deduction(incident):
    # Reference lookup prevents an interrupted/repeated hook from booking twice.
    existing = frappe.get_all("Additional Salary", filters={
        "ref_doctype": incident.doctype, "ref_docname": incident.name, "docstatus": ["!=", 2],
    }, fields=["name", "docstatus", "employee", "company", "salary_component", "payroll_date", "amount"])
    if len(existing) > 1:
        frappe.throw(_("Multiple payroll entries reference this incident. Resolve before proceeding."))
    amount = validate_deduction(incident)
    if existing:
        row = existing[0]
        if (row.docstatus != 1 or row.employee != incident.employee
                or row.company != incident.company or row.salary_component != incident.final_salary_component
                or getdate(row.payroll_date) != getdate(incident.incident_date)
                or flt(row.amount, 2) != amount):
            frappe.throw(_("Existing payroll deduction does not match the incident. Review it first."))
        incident.db_set("additional_salary_ref", row.name)
        return row.name
    doc = frappe.get_doc({
        "doctype": "Additional Salary", "employee": incident.employee,
        "company": incident.company, "salary_component": incident.final_salary_component,
        "amount": amount, "payroll_date": incident.incident_date,
        "overwrite_salary_structure_amount": 0,
        "ref_doctype": incident.doctype, "ref_docname": incident.name,
    })
    doc.flags.ignore_permissions = True
    doc.insert()
    doc.submit()
    incident.db_set("additional_salary_ref", doc.name)
    return doc.name


def cancel_deduction(incident):
    if not incident.additional_salary_ref:
        return
    doc = frappe.get_doc("Additional Salary", incident.additional_salary_ref, for_update=True)
    if doc.ref_doctype != incident.doctype or doc.ref_docname != incident.name or doc.employee != incident.employee:
        frappe.throw(_("Payroll reference does not belong to this incident."))
    require_open_payroll(incident.employee, doc.payroll_date)
    if doc.docstatus == 1:
        doc.flags.ignore_permissions = True
        doc.cancel()
    elif doc.docstatus != 2:
        frappe.throw(_("The referenced payroll deduction is not submitted. Review it first."))
    # Preserve historical reference to the cancelled entry for audit.

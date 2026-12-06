"""Server-side case scope; do not grant new roles or alter native payroll."""
import frappe
from frappe import _


def employee_company(employee, company=None):
    if not employee:
        frappe.throw(_("Employee is required."))
    frappe.has_permission("Employee", "read", doc=employee, throw=True)
    actual = frappe.db.get_value("Employee", employee, "company")
    if not actual or (company and company != actual):
        frappe.throw(_("Employee company does not match the case. Review company scope."))
    frappe.has_permission("Company", "read", doc=actual, throw=True)
    return actual


def scope_case(doc, primary, *related):
    company = employee_company(primary, doc.get("company"))
    for employee in related:
        if employee:
            employee_company(employee, company)
    doc.company = company
    return company


def read_reference(doctype, name):
    doc = frappe.get_doc(doctype, name)
    doc.check_permission("read")
    return doc


def check_reference(doc, reference, subject):
    if reference.get("company") != doc.company or subject != doc.employee:
        frappe.throw(_("The reference does not match the case employee and company."))


def grievance_subject(grievance):
    # The filer and the subject are different people when a grievance names
    # an employee. A grievance without a named subject concerns the filer.
    return grievance.against_employee or grievance.employee

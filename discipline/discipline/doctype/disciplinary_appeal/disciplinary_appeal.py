import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate
from discipline.case_scope import scope_case, read_reference, check_reference, employee_company


class DisciplinaryAppeal(Document):
    def validate(self):
        scope_case(self, self.employee, self.reviewer)
        self.validate_employee_matches_incident()
        self.validate_decision()

    def validate_employee_matches_incident(self):
        if self.disciplinary_incident:
            incident = read_reference("Disciplinary Incident", self.disciplinary_incident)
            check_reference(self, incident, incident.employee)
            if incident.docstatus != 1:
                frappe.throw(_("An appeal must reference a submitted incident."))
            if getdate(self.date_of_appeal) < getdate(incident.incident_date):
                frappe.throw(_("The appeal cannot predate its incident."))

    def validate_decision(self):
        if self.reviewer and self.reviewer == self.employee:
            frappe.throw(_("The subject cannot review their own appeal."))
        if self.status in ("Upheld", "Overturned", "Modified"):
            if not self.reviewer or not self.final_decision_notes:
                frappe.throw(_("Reviewer and final decision notes are required."))

    def before_submit(self):
        if self.status == "Pending":
            frappe.throw(_("Record a final decision before submitting the appeal."))
        # Serialize final decisions on the same case. A cancelled appeal
        # may be superseded by a new one; conflicting live decisions may not.
        incident = frappe.get_doc("Disciplinary Incident", self.disciplinary_incident, for_update=True)
        incident.check_permission("read")
        check_reference(self, incident, incident.employee)
        if incident.docstatus != 1:
            frappe.throw(_("An appeal must reference a submitted incident."))
        existing = frappe.db.get_value("Disciplinary Appeal", {
            "disciplinary_incident": incident.name, "docstatus": 1, "name": ["!=", self.name],
        }, "name", for_update=True)
        if existing:
            frappe.throw(_("This incident already has a submitted appeal decision. Review that decision first."))

    def on_submit(self):
        # An appeal decision is evidence, not authorization to change a paid
        # salary or reverse another document silently.
        if self.status in ("Overturned", "Modified"):
            incident = read_reference("Disciplinary Incident", self.disciplinary_incident)
            if incident.additional_salary_ref:
                self.add_comment("Comment", _(
                    "Financial review required for {0}. Use the original incident's "
                    "cancellation/amendment or the approved closed-payroll correction process."
                ).format(incident.additional_salary_ref))


@frappe.whitelist()
def get_financial_review(name):
    """Read-only review of a final appeal's original financial effect."""
    appeal = read_reference("Disciplinary Appeal", name)
    employee_company(appeal.employee, appeal.company)
    if appeal.docstatus != 1 or appeal.status not in ("Overturned", "Modified"):
        frappe.throw(_("Only a submitted overturned or modified appeal requires this review."))
    incident = read_reference("Disciplinary Incident", appeal.disciplinary_incident)
    check_reference(appeal, incident, incident.employee)
    if not incident.additional_salary_ref:
        return {"state": "manual_review", "message": _("No linked Additional Salary. Review any manual payroll effect.")}
    deduction = read_reference("Additional Salary", incident.additional_salary_ref)
    if (deduction.ref_doctype != incident.doctype or deduction.ref_docname != incident.name
            or deduction.employee != appeal.employee or deduction.company != appeal.company):
        frappe.throw(_("The linked payroll deduction does not match this incident."))
    if deduction.docstatus == 2:
        return {"state": "cancelled", "message": _("The original deduction is cancelled. Review any replacement or adjustment."),
                "additional_salary": deduction.name}
    if deduction.docstatus != 1:
        return {"state": "manual_review", "message": _("The original deduction is not submitted. Review it before correction."),
                "additional_salary": deduction.name}
    day = getdate(deduction.payroll_date)
    closed = bool(frappe.db.exists("Salary Slip", {
        "employee": appeal.employee, "docstatus": 1,
        "start_date": ["<=", day], "end_date": [">=", day],
    }))
    if not closed and "hris" in frappe.get_installed_apps():
        from hris.ipayroll.attendance_guard import get_submitted_salary_slip
        closed = bool(get_submitted_salary_slip(appeal.employee, day))
    message = (_("A submitted payroll period covers this deduction. Use the approved payroll adjustment process.")
               if closed else _("Payroll is open. Review the original incident and deduction through the authorized cancellation/amendment process."))
    return {"state": "closed_payroll" if closed else "open_payroll", "message": message,
            "additional_salary": deduction.name}

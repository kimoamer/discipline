import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate
from discipline.case_scope import scope_case, read_reference, check_reference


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

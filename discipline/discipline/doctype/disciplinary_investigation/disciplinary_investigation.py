import frappe
from frappe import _
from frappe.model.document import Document
from discipline.case_scope import scope_case, read_reference, check_reference, grievance_subject, employee_company


class DisciplinaryInvestigation(Document):
    def validate(self):
        self.validate_reference()
        scope_case(self, self.employee, self.investigator)
        self.validate_employee_matches_reference()
        if self.investigator == self.employee:
            frappe.throw(_("The subject cannot investigate their own case."))
        if self.status == "Completed" and not self.findings:
            frappe.throw(_("Record the investigation findings before completing the case."))

    def validate_reference(self):
        if not self.incident_ref and not self.grievance_ref:
            frappe.throw(_("At least one of Disciplinary Incident or Disciplinary Grievance must be linked."))

    def validate_employee_matches_reference(self):
        if self.incident_ref:
            incident = read_reference("Disciplinary Incident", self.incident_ref)
            check_reference(self, incident, incident.employee)
        if self.grievance_ref:
            grievance = read_reference("Disciplinary Grievance", self.grievance_ref)
            check_reference(self, grievance, grievance_subject(grievance))
            employee_company(grievance.employee, self.company)
            if self.investigator == grievance.employee:
                frappe.throw(_("The grievance filer cannot investigate their own case."))

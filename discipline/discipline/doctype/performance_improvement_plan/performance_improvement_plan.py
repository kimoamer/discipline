import frappe
from frappe.model.document import Document
from frappe.utils import getdate
from discipline.case_scope import scope_case, read_reference, check_reference


class PerformanceImprovementPlan(Document):
    def validate(self):
        scope_case(self, self.employee, self.manager)
        self.validate_dates()
        self.validate_employee_matches_incident()

    def validate_dates(self):
        if self.start_date and self.end_date:
            if getdate(self.end_date) <= getdate(self.start_date):
                frappe.throw("End Date must be after Start Date.")

    def validate_employee_matches_incident(self):
        if self.disciplinary_incident:
            incident = read_reference("Disciplinary Incident", self.disciplinary_incident)
            check_reference(self, incident, incident.employee)

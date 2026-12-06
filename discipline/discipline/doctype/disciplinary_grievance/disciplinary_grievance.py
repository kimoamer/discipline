import frappe
from frappe import _
from frappe.model.document import Document
from discipline.case_scope import scope_case, read_reference


class DisciplinaryGrievance(Document):
    def validate(self):
        self.validate_parties()
        scope_case(self, self.employee, self.against_employee)
        if self.employee_grievance:
            source = read_reference("Employee Grievance", self.employee_grievance)
            if source.raised_by != self.employee:
                frappe.throw(_("The original grievance must have the same filer."))
            if source.grievance_against_party == "Employee" and source.grievance_against != self.against_employee:
                frappe.throw(_("The original grievance names a different employee."))
            if frappe.db.exists("Disciplinary Grievance", {
                "employee_grievance": self.employee_grievance,
                "name": ["!=", self.name],
            }):
                frappe.throw(_("This original grievance already has a disciplinary case."))

    def validate_parties(self):
        if self.against_employee and self.against_employee == self.employee:
            frappe.throw(_("The grievance cannot be filed against the same employee who is filing it."))

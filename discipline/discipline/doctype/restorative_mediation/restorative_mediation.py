import frappe
from frappe.model.document import Document
from frappe.utils import getdate
from discipline.case_scope import scope_case, read_reference, grievance_subject


class RestorativeMediation(Document):
    def validate(self):
        scope_case(self, self.party_1, self.party_2, self.mediator)
        self.validate_parties()
        self.validate_references()
        self.validate_dates()

    def validate_parties(self):
        if self.party_1 and self.party_2 and self.party_1 == self.party_2:
            frappe.throw("Party 1 and Party 2 cannot be the same employee.")
        if self.mediator:
            if self.mediator == self.party_1 or self.mediator == self.party_2:
                frappe.throw("The Mediator cannot be one of the parties in the mediation.")

    def validate_dates(self):
        if self.date and self.follow_up_date:
            if getdate(self.follow_up_date) <= getdate(self.date):
                frappe.throw("Follow Up Date must be after the Mediation Date.")

    def validate_references(self):
        parties = {self.party_1, self.party_2}
        if self.incident_ref:
            incident = read_reference("Disciplinary Incident", self.incident_ref)
            if incident.company != self.company or incident.employee not in parties:
                frappe.throw("Incident must concern a party in the same company.")
        if self.grievance_ref:
            grievance = read_reference("Disciplinary Grievance", self.grievance_ref)
            if (grievance.company != self.company or grievance.employee not in parties
                    or grievance_subject(grievance) not in parties):
                frappe.throw("Grievance must concern the mediation parties in the same company.")

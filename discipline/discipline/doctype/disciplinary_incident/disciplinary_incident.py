import frappe
from frappe import _
from discipline.payroll import validate_deduction, require_open_payroll, book_deduction, cancel_deduction, validate_monthly_cap, _lock_employee
from frappe.model.document import Document
from frappe.utils import add_months, getdate, flt

class DisciplinaryIncident(Document):
    def validate(self):
        self.check_duplicate()
        frappe.has_permission("Employee", "read", doc=self.employee, throw=True)
        company = frappe.db.get_value("Employee", self.employee, "company")
        if not company or (self.company and self.company != company):
            frappe.throw(_("Incident company must match the employee's company."))
        self.company = company
        if self.offence:
            offence = frappe.get_doc("Offence", self.offence)
            offence.check_permission("read")
            if offence.company and offence.company != self.company:
                frappe.throw(_("Offence belongs to another company."))
        self.compute_occurrence_and_recommendation()
    
    def before_submit(self):
        # Coordinate approved decisions and cap checks even when automatic
        # payroll is disabled; a draft validation alone cannot serialize them.
        _lock_employee(self)
        self.check_duplicate(for_update=True)
        self.compute_occurrence_and_recommendation()
        validate_monthly_cap(self, for_update=True)
        
        # If final fields are empty, copy from recommended
        if not self.final_penalty_text:
            self.final_penalty_text = self.recommended_penalty_text
        # A final zero is a valid warning/no financial deduction. Never replace it.
        if flt(self.final_days_deducted) < 0:
            frappe.throw(_("Final days deducted cannot be negative."))
        if flt(self.final_days_deducted) and not self.final_salary_component:
            self.final_salary_component = self.recommended_salary_component
        if frappe.get_single("Discipline Settings").enable_payroll_integration and flt(self.final_days_deducted):
            validate_deduction(self)

    def on_submit(self):
        settings = frappe.get_doc("Discipline Settings")
        if settings.enable_payroll_integration:
            if flt(self.final_days_deducted) > 0:
                self.create_additional_salary()

    def on_cancel(self):
        self.cancel_additional_salary()

    def check_duplicate(self, *, for_update=False):
        settings = frappe.get_single("Discipline Settings")
        if settings.block_duplicates_same_day:
            existing = frappe.db.get_value("Disciplinary Incident", {
                "employee": self.employee,
                "offence": self.offence,
                "incident_date": self.incident_date,
                "name": ("!=", self.name),
                "docstatus": ("!=", 2)
            }, "name", for_update=for_update)
            if existing:
                frappe.throw(f"A Disciplinary Incident already exists for the same employee and offence on this date ({existing}).")

    def compute_occurrence_and_recommendation(self):
        settings = frappe.get_single("Discipline Settings")
        window_months = settings.occurrence_window_months or 12
        
        max_level = settings.max_occurrence_level or 5
        on_max_exceeded = "Apply Last Penalty"
        if self.offence:
            offence_max, offence_on_max = frappe.db.get_value(
                "Offence", self.offence, ["max_occurrence_level", "on_max_exceeded"]
            ) or (None, None)
            if offence_max:
                max_level = int(offence_max)
            if offence_on_max:
                on_max_exceeded = offence_on_max
        
        start_date = add_months(self.incident_date, -window_months)
        
        # Count previous incidents
        count = frappe.db.count("Disciplinary Incident", {
            "employee": self.employee,
            "offence": self.offence,
            "incident_date": ["between", [start_date, self.incident_date]],
            "docstatus": 1,
            "name": ("!=", self.name)
        })
        
        raw_occurrence = count + 1

        if raw_occurrence > max_level and on_max_exceeded == "Block New Incidents":
            frappe.throw(
                f"Max occurrence level ({max_level}) exceeded for offence "
                f"{self.offence}. No further incidents can be recorded for "
                f"employee {self.employee_name or self.employee}."
            )
        
        computed_occurrence = min(raw_occurrence, max_level)
        self.occurrence_no = computed_occurrence
        
        if self.offence:
            offence_doc = frappe.get_doc("Offence", self.offence)
            penalty = next((p for p in offence_doc.penalties if p.occurrence_no == computed_occurrence), None)
            
            if penalty:
                self.recommended_penalty_text = penalty.penalty_text
                self.recommended_days_deducted = penalty.days_deducted
                self.recommended_salary_component = penalty.salary_component or settings.default_deduction_salary_component
            else:
                self.recommended_penalty_text = None
                self.recommended_days_deducted = 0
                self.recommended_salary_component = settings.default_deduction_salary_component

    def create_additional_salary(self):
        return book_deduction(self)

    def before_cancel(self):
        if self.additional_salary_ref:
            require_open_payroll(self.employee, self.incident_date)

    def cancel_additional_salary(self):
        return cancel_deduction(self)

@frappe.whitelist()
def get_recommendation(employee, offence, incident_date, docname=None):
    from frappe.utils import add_months
    frappe.has_permission("Disciplinary Incident", "read", throw=True)
    frappe.has_permission("Disciplinary Incident", "create" if not docname else "write", throw=True)
    if not employee or not offence or not incident_date:
        return {}
    frappe.has_permission("Employee", "read", doc=employee, throw=True)
    offence_doc = frappe.get_doc("Offence", offence)
    offence_doc.check_permission("read")
    if offence_doc.company and offence_doc.company != frappe.db.get_value("Employee", employee, "company"):
        frappe.throw(_("Offence belongs to another company."))
    if docname:
        existing = frappe.get_doc("Disciplinary Incident", docname)
        existing.check_permission("write")
        if existing.employee != employee:
            frappe.throw(_("Incident employee does not match this request."))
    settings = frappe.get_single("Discipline Settings")
    window_months = settings.occurrence_window_months or 12
    
    max_level = settings.max_occurrence_level or 5
    on_max_exceeded = "Apply Last Penalty"
    offence_max, offence_on_max = frappe.db.get_value(
        "Offence", offence, ["max_occurrence_level", "on_max_exceeded"]
    ) or (None, None)
    if offence_max:
        max_level = int(offence_max)
    if offence_on_max:
        on_max_exceeded = offence_on_max
        
    start_date = add_months(incident_date, -window_months)
    
    filters = {
        "employee": employee,
        "offence": offence,
        "incident_date": ["between", [start_date, incident_date]],
        "docstatus": 1
    }
    if docname:
        filters["name"] = ("!=", docname)

    count = frappe.db.count("Disciplinary Incident", filters)
    raw_occurrence = count + 1

    if raw_occurrence > max_level and on_max_exceeded == "Block New Incidents":
        employee_name = frappe.db.get_value("Employee", employee, "employee_name") or employee
        return {
            "blocked": True,
            "message": f"Max occurrence level ({max_level}) exceeded for this offence. "
                       f"No further incidents can be recorded for {employee_name}."
        }
    
    computed_occurrence = min(raw_occurrence, max_level)
    
    offence_doc = frappe.get_doc("Offence", offence)
    penalty = next((p for p in offence_doc.penalties if p.occurrence_no == computed_occurrence), None)
    
    res = {"occurrence_no": computed_occurrence}
    if penalty:
        res["recommended_penalty_text"] = penalty.penalty_text
        res["recommended_days_deducted"] = penalty.days_deducted
        res["recommended_salary_component"] = penalty.salary_component or settings.default_deduction_salary_component
    else:
        res["recommended_penalty_text"] = None
        res["recommended_days_deducted"] = 0
        res["recommended_salary_component"] = settings.default_deduction_salary_component
        
    return res

// Copyright (c) 2026, Hak3em and contributors
// For license information, please see license.txt

frappe.ui.form.on("Disciplinary Appeal", {
    setup: function (frm) {
        frm.set_query("disciplinary_incident", function () {
            return {
                filters: { docstatus: 1 }
            };
        });
        frm.set_query("reviewer", function () {
            return {
                filters: { status: "Active" }
            };
        });
    },
    refresh(frm) {
        if (frm.doc.docstatus !== 1 || !["Overturned", "Modified"].includes(frm.doc.status)) return;
        frm.add_custom_button(__("Review Payroll Effect"), async () => {
            const r = await frappe.call({
                method: "discipline.discipline.doctype.disciplinary_appeal.disciplinary_appeal.get_financial_review",
                args: {name: frm.doc.name}
            });
            if (!r.message) return;
            frappe.msgprint({title: __("Payroll Review"), message: frappe.utils.escape_html(r.message.message)});
        });
    },
    disciplinary_incident: function (frm) {
        if (frm.doc.disciplinary_incident) {
            frappe.db.get_value("Disciplinary Incident", frm.doc.disciplinary_incident, "employee", function (r) {
                if (r && r.employee) {
                    frm.set_value("employee", r.employee);
                }
            });
        }
    }
});

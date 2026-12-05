// Copyright (c) 2026, Hak3em and contributors
// For license information, please see license.txt

frappe.ui.form.on("Disciplinary Incident", {
    setup: function (frm) {
        frm.set_query("offence", function () {
            return {
                filters: { is_active: 1 }
            };
        });
        frm.set_query("reported_by", function () {
            return {
                filters: { status: "Active" }
            };
        });
        frm.set_query("recommended_salary_component", function () {
            return {
                filters: { type: "Deduction" }
            };
        });
        frm.set_query("final_salary_component", function () {
            return {
                filters: { type: "Deduction" }
            };
        });
        frm.set_query("payroll_period", function () {
            return {
                filters: { company: frm.doc.company }
            };
        });
    },
    refresh: function (frm) {
        if (frm.doc.docstatus === 0) {
            frm.add_custom_button(__("Apply Recommendation"), () => {
                frm.set_value({
                    final_penalty_text: frm.doc.recommended_penalty_text,
                    final_days_deducted: frm.doc.recommended_days_deducted || 0,
                    final_salary_component: frm.doc.recommended_salary_component
                });
            });
        }
    },
    employee: function (frm) {
        get_recommendation(frm);
    },
    offence: function (frm) {
        get_recommendation(frm);
    },
    incident_date: function (frm) {
        get_recommendation(frm);
    }
});

function get_recommendation(frm) {
    if (frm.doc.employee && frm.doc.offence && frm.doc.incident_date) {
        frappe.call({
            method: "discipline.discipline.doctype.disciplinary_incident.disciplinary_incident.get_recommendation",
            args: {
                employee: frm.doc.employee,
                offence: frm.doc.offence,
                incident_date: frm.doc.incident_date,
                docname: frm.doc.name !== undefined && frm.doc.__islocal ? null : frm.doc.name
            },
            callback: function (r) {
                if (r.message) {
                    if (r.message.blocked) {
                        frappe.msgprint({
                            title: __("Blocked"),
                            indicator: "red",
                            message: r.message.message
                        });
                        frm.set_value("offence", "");
                        return;
                    }
                    frappe.model.set_value(frm.doctype, frm.docname, "occurrence_no", r.message.occurrence_no);
                    frappe.model.set_value(frm.doctype, frm.docname, "recommended_penalty_text", r.message.recommended_penalty_text);
                    frappe.model.set_value(frm.doctype, frm.docname, "recommended_days_deducted", r.message.recommended_days_deducted);
                    frappe.model.set_value(frm.doctype, frm.docname, "recommended_salary_component", r.message.recommended_salary_component);

                    // Also set final if they are empty
                    if (!frm.doc.final_penalty_text) {
                        frappe.model.set_value(frm.doctype, frm.docname, "final_penalty_text", r.message.recommended_penalty_text);
                    }
                    // The final amount is a decision, including zero.
                    // Populate a new form once; never restore a cleared deduction.
                    if (frm.is_new() && !frm.__discipline_recommendation_initialized) {
                        frm.__discipline_recommendation_initialized = true;
                        frappe.model.set_value(frm.doctype, frm.docname, "final_days_deducted", r.message.recommended_days_deducted);
                    }
                    if (!frm.doc.final_salary_component) {
                        frappe.model.set_value(frm.doctype, frm.docname, "final_salary_component", r.message.recommended_salary_component);
                    }
                }
            }
        });
    }
}

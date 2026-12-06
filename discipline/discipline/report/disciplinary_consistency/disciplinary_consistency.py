# Copyright (c) 2026, Hak3em and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt

def execute(filters=None):
    if not filters:
        filters = {}

    columns = get_columns()
    data = get_data(filters)
    chart = get_chart(data)

    return columns, data, None, chart

def get_columns():
    return [
        {
            "fieldname": "offence",
            "label": "Offence",
            "fieldtype": "Link",
            "options": "Offence",
            "width": 150
        },
        {
            "fieldname": "employee",
            "label": "Employee",
            "fieldtype": "Link",
            "options": "Employee",
            "width": 150
        },
        {
            "fieldname": "employee_name",
            "label": "Employee Name",
            "fieldtype": "Data",
            "width": 140
        },
        {
            "fieldname": "incident_date",
            "label": "Incident Date",
            "fieldtype": "Date",
            "width": 120
        },
        {
            "fieldname": "occurrence_no",
            "label": "Occurrence No",
            "fieldtype": "Int",
            "width": 120
        },
        {
            "fieldname": "recommended_days_deducted",
            "label": "Recommended Days Deducted",
            "fieldtype": "Float",
            "width": 200
        },
        {
            "fieldname": "final_days_deducted",
            "label": "Final Days Deducted",
            "fieldtype": "Float",
            "width": 150
        },
        {
            "fieldname": "difference",
            "label": "Difference (Final - Rec)",
            "fieldtype": "Float",
            "width": 180
        },
        {
            "fieldname": "name",
            "label": "Disciplinary Incident",
            "fieldtype": "Link",
            "options": "Disciplinary Incident",
            "width": 150
        }
    ]

def get_data(filters):
    conditions = [["docstatus", "=", 1]]
    for field in ("company", "employee", "offence"):
        if filters.get(field):
            conditions.append([field, "=", filters[field]])
    if filters.get("from_date"):
        conditions.append(["incident_date", ">=", filters["from_date"]])
    if filters.get("to_date"):
        conditions.append(["incident_date", "<=", filters["to_date"]])
    data = frappe.get_list(
        "Disciplinary Incident", filters=conditions,
        fields=["name", "employee", "employee_name", "offence", "incident_date",
                "occurrence_no", "recommended_days_deducted", "final_days_deducted"],
        order_by="incident_date desc, offence", limit_page_length=0,
    )
    for row in data:
        row["difference"] = flt(row.get("final_days_deducted")) - flt(row.get("recommended_days_deducted"))
    return data

def get_chart(data):
    if not data:
        return None
        
    labels = []
    differences = []
    
    for row in data:
        name = row.get("name")
        diff = row.get("difference", 0)
        
        labels.append(name)
        differences.append(diff)
        
    chart = {
        "data": {
            "labels": labels,
            "datasets": [
                {
                    "name": "Variation from Recommendation (Days)",
                    "values": differences
                }
            ]
        },
        "type": "bar",
        "colors": ["#fc4f4f"]
    }
    
    return chart

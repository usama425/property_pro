# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	days = cint(filters.days) or 90
	data = get_data(filters, days)
	return get_columns(), data, None, get_chart(data)


def get_columns():
	return [
		{
			"fieldname": "lease",
			"label": _("Lease"),
			"fieldtype": "Link",
			"options": "Lease Contract",
			"width": 150,
		},
		{
			"fieldname": "property_unit",
			"label": _("Unit"),
			"fieldtype": "Link",
			"options": "Property Unit",
			"width": 120,
		},
		{"fieldname": "property_name", "label": _("Property"), "fieldtype": "Data", "width": 160},
		{"fieldname": "tenant_name", "label": _("Tenant"), "fieldtype": "Data", "width": 170},
		{"fieldname": "end_date", "label": _("Ends On"), "fieldtype": "Date", "width": 105},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 90},
		{"fieldname": "monthly_rent", "label": _("Monthly Rent"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "renewal_status", "label": _("Renewal"), "fieldtype": "Data", "width": 130},
		{
			"fieldname": "renewal",
			"label": _("Renewal Lease"),
			"fieldtype": "Link",
			"options": "Lease Contract",
			"width": 150,
		},
	]


def get_data(filters, days):
	today = nowdate()
	values = {"today": today, "until": add_days(today, days), "property": filters.property}
	condition = "and lc.property = %(property)s" if filters.property else ""
	rows = frappe.db.sql(
		f"""
		select
			lc.name as lease, lc.property_unit, lc.property_name, lc.tenant_name, lc.end_date, lc.monthly_rent,
			r.name as renewal, r.docstatus as renewal_docstatus
		from `tabLease Contract` lc
		left join `tabLease Contract` r on r.renewed_from = lc.name and r.docstatus < 2
		where lc.docstatus = 1 and lc.status in ('Active', 'Renewed')
			and lc.end_date between %(today)s and %(until)s {condition}
		order by lc.end_date
		""",
		values,
		as_dict=True,
	)
	for row in rows:
		row.days_left = date_diff(row.end_date, today)
		if row.renewal is None:
			row.renewal_status = _("Not Started")
		else:
			row.renewal_status = _("Renewed") if row.renewal_docstatus == 1 else _("Draft Renewal")
	return rows


def get_chart(data):
	if not data:
		return None
	buckets = {_("0-30 days"): 0, _("31-60 days"): 0, _("61-90 days"): 0, _("90+ days"): 0}
	for row in data:
		key = list(buckets)[
			0 if row.days_left <= 30 else 1 if row.days_left <= 60 else 2 if row.days_left <= 90 else 3
		]
		buckets[key] += 1
	return {
		"data": {
			"labels": list(buckets),
			"datasets": [{"name": _("Leases"), "values": list(buckets.values())}],
		},
		"type": "bar",
		"colors": ["#f59f00"],
	}

# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate

BUCKETS = [
	("not_due", _("Not Due")),
	("b0_30", "0-30"),
	("b31_60", "31-60"),
	("b61_90", "61-90"),
	("b90", "90+"),
]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.as_on_date = getdate(filters.as_on_date or nowdate())
	data = get_data(filters)
	return get_columns(), data, None, get_chart(data), get_summary(data)


def get_columns():
	cols = [
		{"fieldname": "tenant", "label": _("Tenant"), "fieldtype": "Link", "options": "Tenant", "width": 110},
		{"fieldname": "tenant_name", "label": _("Tenant Name"), "fieldtype": "Data", "width": 170},
		{"fieldname": "property_unit", "label": _("Unit(s)"), "fieldtype": "Data", "width": 140},
		{"fieldname": "invoices", "label": _("Invoices"), "fieldtype": "Int", "width": 80},
		{"fieldname": "outstanding", "label": _("Outstanding"), "fieldtype": "Currency", "width": 130},
	]
	cols += [{"fieldname": f, "label": label, "fieldtype": "Currency", "width": 110} for f, label in BUCKETS]
	cols.append({"fieldname": "oldest_due", "label": _("Oldest Due Date"), "fieldtype": "Date", "width": 120})
	return cols


def bucket_for(days_overdue: int) -> str:
	if days_overdue <= 0:
		return "not_due"
	if days_overdue <= 30:
		return "b0_30"
	if days_overdue <= 60:
		return "b31_60"
	if days_overdue <= 90:
		return "b61_90"
	return "b90"


def get_data(filters):
	conditions = [
		"si.docstatus = 1",
		"si.outstanding_amount > 0",
		"coalesce(si.lease_contract, '') != ''",
		"si.posting_date <= %(d)s",
	]
	if filters.company:
		conditions.append("si.company = %(company)s")
	if filters.property:
		conditions.append("si.property = %(property)s")

	invoices = frappe.db.sql(
		f"""
		select si.name, si.customer, si.property_unit, si.due_date, si.outstanding_amount, t.name as tenant, t.tenant_name
		from `tabSales Invoice` si
		left join `tabTenant` t on t.customer = si.customer
		where {" and ".join(conditions)}
		order by si.due_date
		""",
		{"d": filters.as_on_date, "company": filters.company, "property": filters.property},
		as_dict=True,
	)
	tenants = {}
	for inv in invoices:
		key = inv.tenant or inv.customer
		row = tenants.setdefault(
			key,
			frappe._dict(
				tenant=inv.tenant,
				tenant_name=inv.tenant_name or inv.customer,
				units=set(),
				invoices=0,
				outstanding=0,
				oldest_due=inv.due_date,
				**{f: 0 for f, _l in BUCKETS},
			),
		)
		row.units.add(inv.property_unit or "")
		row.invoices += 1
		row.outstanding += flt(inv.outstanding_amount)
		row[bucket_for(date_diff(filters.as_on_date, inv.due_date))] += flt(inv.outstanding_amount)
		row.oldest_due = min(getdate(row.oldest_due), getdate(inv.due_date))

	data = []
	for row in sorted(tenants.values(), key=lambda r: -r.outstanding):
		row.property_unit = ", ".join(sorted(u for u in row.pop("units") if u))
		data.append(row)
	return data


def get_chart(data):
	if not data:
		return None
	return {
		"data": {
			"labels": [label for _f, label in BUCKETS],
			"datasets": [
				{"name": _("Outstanding"), "values": [sum(flt(d[f]) for d in data) for f, _l in BUCKETS]}
			],
		},
		"type": "bar",
		"colors": ["#e8590c"],
	}


def get_summary(data):
	total = sum(flt(d.outstanding) for d in data)
	over_90 = sum(flt(d.b90) for d in data)
	return [
		{"label": _("Tenants with Dues"), "value": len(data), "datatype": "Int"},
		{"label": _("Total Outstanding"), "value": total, "datatype": "Currency", "indicator": "orange"},
		{"label": _("Over 90 Days"), "value": over_90, "datatype": "Currency", "indicator": "red"},
	]

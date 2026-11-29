# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_months, flt, getdate, nowdate

GROUP_FIELDS = {
	"Category": "category",
	"Property": "property",
	"Priority": "priority",
	"Assigned To": "assigned_to",
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_months(nowdate(), -3))
	filters.to_date = getdate(filters.to_date or nowdate())
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date cannot be after To Date."))
	group_by = filters.group_by if filters.group_by in GROUP_FIELDS else "Category"
	data = get_data(filters, GROUP_FIELDS[group_by])
	return get_columns(group_by), data, None, get_chart(data), get_summary(data)


def get_columns(group_by):
	options = {"Category": "Maintenance Category", "Property": "Property", "Assigned To": "User"}.get(
		group_by
	)
	group_col = {
		"fieldname": "group_value",
		"label": _(group_by),
		"width": 180,
		"fieldtype": "Link" if options else "Data",
		"options": options,
	}
	return [
		group_col,
		{"fieldname": "total", "label": _("Requests"), "fieldtype": "Int", "width": 90},
		{"fieldname": "open", "label": _("Open"), "fieldtype": "Int", "width": 80},
		{"fieldname": "resolved", "label": _("Resolved"), "fieldtype": "Int", "width": 90},
		{"fieldname": "breached", "label": _("SLA Breached"), "fieldtype": "Int", "width": 110},
		{"fieldname": "sla_compliance", "label": _("SLA Compliance %"), "fieldtype": "Percent", "width": 140},
		{
			"fieldname": "avg_hours",
			"label": _("Avg Resolution (Hours)"),
			"fieldtype": "Float",
			"width": 170,
			"precision": 1,
		},
		{"fieldname": "total_cost", "label": _("Total Cost"), "fieldtype": "Currency", "width": 120},
		{
			"fieldname": "avg_rating",
			"label": _("Avg Rating (/5)"),
			"fieldtype": "Float",
			"width": 120,
			"precision": 1,
		},
	]


def get_data(filters, field):
	conditions = ["date(reported_on) between %(from_date)s and %(to_date)s", "status != 'Cancelled'"]
	if filters.property:
		conditions.append("property = %(property)s")
	rows = frappe.db.sql(
		f"""
		select
			coalesce({field}, '') as group_value,
			count(*) as total,
			sum(status in ('Open', 'Assigned', 'In Progress', 'On Hold')) as open,
			sum(status in ('Resolved', 'Closed')) as resolved,
			sum(is_overdue = 1) as breached,
			avg(case when status in ('Resolved', 'Closed') then resolution_hours end) as avg_hours,
			sum(coalesce(total_cost, 0)) as total_cost,
			avg(case when tenant_rating > 0 then tenant_rating * 5 end) as avg_rating
		from `tabMaintenance Request`
		where {" and ".join(conditions)}
		group by coalesce({field}, '')
		order by total desc
		""",
		filters,
		as_dict=True,
	)
	for row in rows:
		row.group_value = row.group_value or _("Not Set")
		row.sla_compliance = flt((row.total - flt(row.breached)) * 100 / row.total, 1) if row.total else 0
	return rows


def get_chart(data):
	if not data:
		return None
	return {
		"data": {
			"labels": [d.group_value for d in data],
			"datasets": [
				{"name": _("Resolved"), "values": [flt(d.resolved) for d in data]},
				{"name": _("Open"), "values": [flt(d.open) for d in data]},
			],
		},
		"type": "bar",
		"barOptions": {"stacked": 1},
		"colors": ["#2f9e44", "#e03131"],
	}


def get_summary(data):
	total = sum(d.total for d in data)
	breached = sum(flt(d.breached) for d in data)
	return [
		{"label": _("Requests"), "value": total, "datatype": "Int"},
		{
			"label": _("Open"),
			"value": sum(flt(d.open) for d in data),
			"datatype": "Int",
			"indicator": "orange",
		},
		{
			"label": _("SLA Compliance"),
			"value": flt((total - breached) * 100 / total, 1) if total else 100,
			"datatype": "Percent",
			"indicator": "green" if not total or breached / total <= 0.1 else "red",
		},
		{"label": _("Total Cost"), "value": sum(flt(d.total_cost) for d in data), "datatype": "Currency"},
	]

# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate

from property_pro.utils.schedule import escalated_rent


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.as_on_date = getdate(filters.as_on_date or nowdate())
	data = get_data(filters)
	return get_columns(), data, None, None, get_summary(data)


def get_columns():
	return [
		{
			"fieldname": "property_unit",
			"label": _("Unit"),
			"fieldtype": "Link",
			"options": "Property Unit",
			"width": 120,
		},
		{"fieldname": "property_name", "label": _("Property"), "fieldtype": "Data", "width": 160},
		{"fieldname": "tenant", "label": _("Tenant"), "fieldtype": "Link", "options": "Tenant", "width": 110},
		{"fieldname": "tenant_name", "label": _("Tenant Name"), "fieldtype": "Data", "width": 160},
		{
			"fieldname": "lease",
			"label": _("Lease"),
			"fieldtype": "Link",
			"options": "Lease Contract",
			"width": 150,
		},
		{"fieldname": "start_date", "label": _("Start"), "fieldtype": "Date", "width": 100},
		{"fieldname": "end_date", "label": _("End"), "fieldtype": "Date", "width": 100},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 90},
		{
			"fieldname": "current_rent",
			"label": _("Current Monthly Rent"),
			"fieldtype": "Currency",
			"width": 150,
		},
		{
			"fieldname": "monthly_charges",
			"label": _("Monthly Charges"),
			"fieldtype": "Currency",
			"width": 130,
		},
		{"fieldname": "billing_frequency", "label": _("Billing"), "fieldtype": "Data", "width": 95},
		{"fieldname": "deposit_held", "label": _("Deposit Held"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "outstanding", "label": _("Outstanding"), "fieldtype": "Currency", "width": 120},
	]


def get_data(filters):
	conditions = [
		"lc.docstatus = 1",
		"lc.start_date <= %(d)s",
		"coalesce(lc.termination_date, lc.end_date) >= %(d)s",
		"lc.status in ('Active', 'Renewed', 'Terminated')",
	]
	if filters.property:
		conditions.append("lc.property = %(property)s")
	if filters.tenant:
		conditions.append("lc.tenant = %(tenant)s")

	leases = frappe.db.sql(
		f"""
		select
			lc.name as lease, lc.property_unit, lc.property_name, lc.tenant, lc.tenant_name,
			lc.start_date, coalesce(lc.termination_date, lc.end_date) as end_date,
			lc.monthly_rent, lc.escalation_percent, lc.billing_frequency,
			lc.deposit_received as deposit_held, lc.total_outstanding as outstanding,
			(select coalesce(sum(c.amount), 0) from `tabLease Charge` c where c.parent = lc.name and c.parenttype = 'Lease Contract') as monthly_charges
		from `tabLease Contract` lc
		where {" and ".join(conditions)}
		order by lc.property_name, lc.property_unit
		""",
		{"d": filters.as_on_date, "property": filters.property, "tenant": filters.tenant},
		as_dict=True,
	)
	for row in leases:
		row.current_rent = flt(
			escalated_rent(row.monthly_rent, row.escalation_percent, row.start_date, filters.as_on_date), 2
		)
		row.days_left = date_diff(row.end_date, filters.as_on_date)
	return leases


def get_summary(data):
	return [
		{"label": _("Leased Units"), "value": len(data), "datatype": "Int"},
		{
			"label": _("Monthly Rent Roll"),
			"value": sum(d.current_rent + flt(d.monthly_charges) for d in data),
			"datatype": "Currency",
			"indicator": "green",
		},
		{
			"label": _("Deposits Held"),
			"value": sum(flt(d.deposit_held) for d in data),
			"datatype": "Currency",
		},
		{
			"label": _("Outstanding"),
			"value": sum(flt(d.outstanding) for d in data),
			"datatype": "Currency",
			"indicator": "red",
		},
	]

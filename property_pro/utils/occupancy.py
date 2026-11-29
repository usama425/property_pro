"""Unit status and property occupancy figures derived from leases."""

import frappe
from frappe.utils import flt, getdate, nowdate

# A lease holds its unit while Active or Renewed (until its end date), or Terminated (until the termination date).
EFFECTIVE_END = "coalesce(termination_date, end_date)"
HOLDING = "docstatus = 1 and (status in ('Active', 'Renewed') or (status = 'Terminated' and termination_date is not null))"


def _lease_query(condition: str, values: dict, order: str):
	rows = frappe.db.sql(
		f"""
		select name, tenant, {EFFECTIVE_END} as end_date
		from `tabLease Contract`
		where property_unit = %(unit)s and {HOLDING} and {condition}
		order by {order}
		limit 1
		""",
		values,
		as_dict=True,
	)
	return rows[0] if rows else None


def get_current_lease(unit: str, on_date=None):
	return _lease_query(
		f"start_date <= %(d)s and {EFFECTIVE_END} >= %(d)s",
		{"unit": unit, "d": getdate(on_date or nowdate())},
		"start_date desc",
	)


def get_upcoming_lease(unit: str, on_date=None):
	return _lease_query(
		"start_date > %(d)s and status = 'Active'",
		{"unit": unit, "d": getdate(on_date or nowdate())},
		"start_date asc",
	)


def refresh_unit_status(unit: str):
	"""Occupied while a lease covers today, Reserved while one is about to start, otherwise Vacant.

	Manual statuses (Reserved, Under Maintenance) are kept when there is no lease behind the unit.
	"""
	doc = frappe.db.get_value("Property Unit", unit, ["status", "current_lease", "property"], as_dict=True)
	if not doc:
		return
	current = get_current_lease(unit)
	upcoming = None if current else get_upcoming_lease(unit)

	if current:
		values = {
			"status": "Occupied",
			"current_lease": current.name,
			"current_tenant": current.tenant,
			"lease_end_date": current.end_date,
		}
	elif upcoming:
		values = {
			"status": "Reserved",
			"current_lease": upcoming.name,
			"current_tenant": upcoming.tenant,
			"lease_end_date": upcoming.end_date,
		}
	else:
		status = doc.status
		if status == "Occupied" or (status == "Reserved" and doc.current_lease):
			status = "Vacant"
		values = {"status": status, "current_lease": None, "current_tenant": None, "lease_end_date": None}

	values["tenant_name"] = (
		frappe.db.get_value("Tenant", values["current_tenant"], "tenant_name")
		if values["current_tenant"]
		else None
	)
	frappe.db.set_value("Property Unit", unit, values)
	update_property_occupancy(doc.property)


def update_property_occupancy(property_name: str | None):
	if not property_name:
		return
	counts = dict(
		frappe.db.sql(
			"select status, count(*) from `tabProperty Unit` where property = %s group by status",
			property_name,
		)
	)
	total = sum(counts.values())
	occupied = counts.get("Occupied", 0)
	frappe.db.set_value(
		"Property",
		property_name,
		{
			"total_units": total,
			"occupied_units": occupied,
			"vacant_units": counts.get("Vacant", 0),
			"occupancy_rate": flt(occupied * 100 / total, 2) if total else 0,
		},
		update_modified=False,
	)


def is_unit_free(unit: str, start_date, end_date, exclude: str | None = None) -> str | None:
	"""Return the clashing lease name if a submitted lease holds the unit during any part of the period."""
	rows = frappe.db.sql(
		f"""
		select name from `tabLease Contract`
		where property_unit = %(unit)s and {HOLDING}
			and start_date <= %(end)s and {EFFECTIVE_END} >= %(start)s
			and name != %(exclude)s
		limit 1
		""",
		{"unit": unit, "start": getdate(start_date), "end": getdate(end_date), "exclude": exclude or ""},
	)
	return rows[0][0] if rows else None

"""Test data builders that don't need ERPNext accounting set up."""

import frappe


def make_owner(name="_Test Owner"):
	existing = frappe.db.get_value("Property Owner", {"owner_name": name})
	if existing:
		return existing
	return (
		frappe.get_doc({"doctype": "Property Owner", "owner_name": name, "management_fee_percent": 8})
		.insert()
		.name
	)


def make_property(name="_Test Towers", abbr="TT"):
	existing = frappe.db.get_value("Property", {"abbr": abbr})
	if existing:
		return existing
	return (
		frappe.get_doc(
			{"doctype": "Property", "property_name": name, "abbr": abbr, "property_owner": make_owner()}
		)
		.insert()
		.name
	)


def make_unit(unit_number="101", property_name=None, market_rent=40000):
	prop = property_name or make_property()
	abbr = frappe.db.get_value("Property", prop, "abbr")
	name = f"{abbr}-{unit_number}"
	if frappe.db.exists("Property Unit", name):
		return name
	return (
		frappe.get_doc(
			{
				"doctype": "Property Unit",
				"property": prop,
				"unit_number": unit_number,
				"market_rent": market_rent,
			}
		)
		.insert()
		.name
	)


def make_tenant(name="_Test Tenant", mobile="03001112233"):
	existing = frappe.db.get_value("Tenant", {"tenant_name": name})
	if existing:
		return existing
	return frappe.get_doc({"doctype": "Tenant", "tenant_name": name, "mobile_no": mobile}).insert().name


def make_lease(unit, tenant, start="2026-01-01", end="2026-12-31", rent=40000, **kw):
	return frappe.get_doc(
		{
			"doctype": "Lease Contract",
			"tenant": tenant,
			"property_unit": unit,
			"start_date": start,
			"end_date": end,
			"monthly_rent": rent,
			**kw,
		}
	).insert()

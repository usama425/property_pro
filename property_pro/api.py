"""Whitelisted endpoints for the desk Occupancy Board and the tenant / owner portal."""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime, nowdate

from property_pro.utils.permissions import get_owner_properties, is_staff
from property_pro.utils.portal import get_portal_owner, get_portal_tenant

PRINT_FORMATS = {
	"Lease Contract": "PropertyPro Lease Agreement",
	"Owner Statement": "PropertyPro Owner Statement",
	"Security Deposit": "PropertyPro Deposit Receipt",
}


# ---------------------------------------------------------------- desk
@frappe.whitelist()
def get_occupancy_board(property: str | None = None, unit_type: str | None = None) -> dict:
	"""Units grouped by property for the Occupancy Board page."""
	frappe.has_permission("Property Unit", "read", throw=True)
	filters = {}
	if property:
		filters["property"] = property
	if unit_type:
		filters["unit_type"] = unit_type
	units = frappe.get_list(
		"Property Unit",
		filters=filters,
		fields=[
			"name",
			"unit_number",
			"property",
			"property_name",
			"unit_type",
			"floor",
			"status",
			"market_rent",
			"current_lease",
			"current_tenant",
			"tenant_name",
			"lease_end_date",
		],
		order_by="property_name asc, floor asc, unit_number asc",
		limit_page_length=0,
	)
	leases = [u.current_lease for u in units if u.current_lease]
	rents, outstanding = {}, {}
	if leases:
		for row in frappe.get_all(
			"Lease Contract",
			filters={"name": ("in", leases)},
			fields=["name", "monthly_rent", "total_outstanding"],
		):
			rents[row.name] = row.monthly_rent
			outstanding[row.name] = row.total_outstanding
	open_requests = dict(
		frappe.db.sql(
			"""
			select property_unit, count(*) from `tabMaintenance Request`
			where status in ('Open', 'Assigned', 'In Progress', 'On Hold')
			group by property_unit
			"""
		)
	)

	properties, counts = {}, {"Vacant": 0, "Reserved": 0, "Occupied": 0, "Under Maintenance": 0}
	for u in units:
		u.monthly_rent = rents.get(u.current_lease)
		u.outstanding = flt(outstanding.get(u.current_lease))
		u.open_requests = cint(open_requests.get(u.name))
		u.expiring = bool(u.lease_end_date and (frappe.utils.date_diff(u.lease_end_date, nowdate()) <= 60))
		counts[u.status] = counts.get(u.status, 0) + 1
		prop = properties.setdefault(
			u.property, {"name": u.property, "property_name": u.property_name, "units": []}
		)
		prop["units"].append(u)

	for prop in properties.values():
		total = len(prop["units"])
		occupied = sum(1 for u in prop["units"] if u.status == "Occupied")
		prop["occupancy"] = flt(occupied * 100 / total, 1) if total else 0
	total = len(units)
	return {
		"properties": list(properties.values()),
		"counts": counts,
		"total": total,
		"occupancy": flt(counts["Occupied"] * 100 / total, 1) if total else 0,
	}


# ---------------------------------------------------------------- tenant portal
@frappe.whitelist(methods=["POST"])
def submit_maintenance_request(
	property_unit: str, subject: str, description: str, category: str | None = None
) -> str:
	tenant = get_portal_tenant()
	if not frappe.db.get_single_value("Property Settings", "allow_tenant_maintenance_requests"):
		frappe.throw(_("Maintenance requests are not accepted online. Please contact the property office."))
	if property_unit not in get_tenant_units(tenant):
		frappe.throw(_("You can only raise requests for units you lease."), frappe.PermissionError)
	if not (subject or "").strip() or not (description or "").strip():
		frappe.throw(_("Please enter a subject and a description."))
	if category and not frappe.db.exists("Maintenance Category", category):
		category = None

	request = frappe.get_doc(
		{
			"doctype": "Maintenance Request",
			"subject": subject.strip()[:140],
			"description": description.strip(),
			"property_unit": property_unit,
			"tenant": tenant,
			"category": category,
			"source": "Portal",
			"reported_on": now_datetime(),
		}
	)
	request.insert(ignore_permissions=True)
	return request.name


@frappe.whitelist(methods=["POST"])
def rate_maintenance_request(name: str, rating: float, feedback: str | None = None):
	tenant = get_portal_tenant()
	request = frappe.get_doc("Maintenance Request", name)
	if request.tenant != tenant:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if request.status not in ("Resolved", "Closed"):
		frappe.throw(_("You can rate a request once it is resolved."))
	# Rating fields store 0-1; the portal sends 1-5 stars.
	stars = min(max(flt(rating), 1), 5)
	request.db_set({"tenant_rating": stars / 5, "tenant_feedback": (feedback or "").strip()[:500]})
	if request.status == "Resolved":
		request.db_set("status", "Closed")


def get_tenant_units(tenant: str) -> list[str]:
	"""Units the tenant currently leases (or is about to)."""
	return frappe.get_all(
		"Lease Contract",
		filters={
			"tenant": tenant,
			"docstatus": 1,
			"status": ("in", ("Active", "Renewed", "Terminated")),
			"end_date": (">=", nowdate()),
		},
		pluck="property_unit",
		distinct=True,
	)


# ---------------------------------------------------------------- downloads
def _send_pdf(doctype: str, name: str, print_format: str | None):
	frappe.local.response.filename = f"{name}.pdf"
	frappe.local.response.filecontent = frappe.get_print(doctype, name, print_format, as_pdf=True)
	frappe.local.response.type = "pdf"


@frappe.whitelist()
def download_invoice(name: str):
	"""Tenants download their own rent invoices; staff can download any."""
	customer = frappe.db.get_value("Sales Invoice", name, "customer")
	if not customer:
		frappe.throw(_("Invoice not found"), frappe.DoesNotExistError)
	if not is_staff():
		tenant = get_portal_tenant()
		if frappe.db.get_value("Tenant", tenant, "customer") != customer:
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		if frappe.db.get_value("Sales Invoice", name, "docstatus") != 1:
			frappe.throw(_("This invoice is not available yet."))
		frappe.flags.ignore_print_permissions = True
	_send_pdf("Sales Invoice", name, None)


@frappe.whitelist()
def download_document(doctype: str, name: str):
	"""PDF of a lease, deposit receipt or owner statement. Row-level permission hooks decide access."""
	if doctype not in PRINT_FORMATS:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	_send_pdf(doctype, name, PRINT_FORMATS[doctype])


# ---------------------------------------------------------------- owner portal
def get_owner_dashboard(owner: str) -> dict:
	properties = frappe.get_all(
		"Property",
		filters={"name": ("in", get_owner_properties(owner))},
		fields=[
			"name",
			"property_name",
			"city",
			"total_units",
			"occupied_units",
			"vacant_units",
			"occupancy_rate",
		],
		order_by="property_name asc",
	)
	statements = frappe.get_all(
		"Owner Statement",
		filters={"property_owner": owner, "docstatus": 1},
		fields=[
			"name",
			"from_date",
			"to_date",
			"total_collected",
			"management_fee",
			"total_expenses",
			"net_payout",
		],
		order_by="to_date desc",
	)
	return {"properties": properties, "statements": statements}


@frappe.whitelist()
def get_my_owner_dashboard() -> dict:
	return get_owner_dashboard(get_portal_owner())

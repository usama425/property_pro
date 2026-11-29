"""Row-level permission rules.

* Tenants (portal users) see only their own tenant record, leases, deposits and maintenance requests.
* Property Owners (portal users) see only their own properties, units and statements.
* Maintenance Technicians who are not managers see only the requests assigned to them.
* Staff roles are not restricted here; normal DocType permissions apply to them.
"""

import frappe

STAFF_ROLES = {"System Manager", "Property Manager", "Leasing Agent", "Accounts Manager", "Accounts User"}
PORTAL_ROLES = {"Tenant", "Property Owner"}


def _roles(user=None) -> set:
	return set(frappe.get_roles(user or frappe.session.user))


def is_staff(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(_roles(user) & STAFF_ROLES)


def has_app_permission() -> bool:
	return is_staff() or "Maintenance Technician" in _roles()


def get_tenant_for_user(user=None) -> str | None:
	return frappe.db.get_value("Tenant", {"user": user or frappe.session.user}, "name")


def get_owner_for_user(user=None) -> str | None:
	return frappe.db.get_value("Property Owner", {"user": user or frappe.session.user}, "name")


def get_owner_properties(owner: str | None) -> list[str]:
	return frappe.get_all("Property", filters={"property_owner": owner}, pluck="name") if owner else []


def _in(values: list[str]) -> str:
	return "({})".format(", ".join(frappe.db.escape(v) for v in values)) if values else "('')"


def _restricted(user, role: str) -> bool:
	"""True when the user must be limited to their own records for this portal role."""
	return not is_staff(user) and role in _roles(user)


# ---------------------------------------------------------------- tenant scope
def tenant_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not _restricted(user, "Tenant"):
		return ""
	return f"`tabTenant`.`name` = {frappe.db.escape(get_tenant_for_user(user) or '')}"


def _tenant_owned(doctype: str, user=None) -> str:
	user = user or frappe.session.user
	if not _restricted(user, "Tenant"):
		return ""
	return f"`tab{doctype}`.`tenant` = {frappe.db.escape(get_tenant_for_user(user) or '')}"


def lease_contract_query(user=None, doctype=None):
	return _tenant_owned("Lease Contract", user)


def security_deposit_query(user=None, doctype=None):
	return _tenant_owned("Security Deposit", user)


def maintenance_request_query(user=None, doctype=None):
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	roles = _roles(user)
	if "Maintenance Technician" in roles:
		return f"`tabMaintenance Request`.`assigned_to` = {frappe.db.escape(user)}"
	if "Tenant" in roles:
		return f"`tabMaintenance Request`.`tenant` = {frappe.db.escape(get_tenant_for_user(user) or '')}"
	return ""


def has_tenant_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not _restricted(user, "Tenant"):
		return True
	return doc.name == get_tenant_for_user(user)


def has_tenant_owned_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not _restricted(user, "Tenant"):
		return True
	return ptype in ("read", "print") and doc.tenant == get_tenant_for_user(user)


def has_maintenance_request_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	roles = _roles(user)
	if "Maintenance Technician" in roles:
		return doc.assigned_to == user or (ptype == "create")
	if "Tenant" in roles:
		return doc.tenant == get_tenant_for_user(user)
	return True


# ---------------------------------------------------------------- owner scope
def property_owner_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return ""
	return f"`tabProperty Owner`.`name` = {frappe.db.escape(get_owner_for_user(user) or '')}"


def property_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return ""
	return f"`tabProperty`.`property_owner` = {frappe.db.escape(get_owner_for_user(user) or '')}"


def property_unit_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return ""
	return f"`tabProperty Unit`.`property` in {_in(get_owner_properties(get_owner_for_user(user)))}"


def owner_statement_query(user=None, doctype=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return ""
	owner = frappe.db.escape(get_owner_for_user(user) or "")
	return f"`tabOwner Statement`.`property_owner` = {owner} and `tabOwner Statement`.`docstatus` = 1"


def has_property_owner_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return True
	return ptype in ("read", "print") and doc.name == get_owner_for_user(user)


def has_property_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return True
	return ptype in ("read", "print") and doc.property_owner == get_owner_for_user(user)


def has_property_unit_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return True
	return ptype in ("read", "print") and doc.property in get_owner_properties(get_owner_for_user(user))


def has_owner_statement_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not _restricted(user, "Property Owner"):
		return True
	return (
		ptype in ("read", "print") and doc.docstatus == 1 and doc.property_owner == get_owner_for_user(user)
	)


# ---------------------------------------------------------------- housekeeping
def unlink_user_on_delete(doc, method=None):
	"""Clear portal links when a User is deleted so the Tenant / Owner records stay valid."""
	for doctype in ("Tenant", "Property Owner"):
		frappe.db.set_value(doctype, {"user": doc.name}, "user", None)

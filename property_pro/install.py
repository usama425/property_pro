import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = {
	# role: desk access
	"Property Manager": 1,
	"Leasing Agent": 1,
	"Maintenance Technician": 1,
	"Tenant": 0,
	"Property Owner": 0,
}

UNIT_TYPES = ["Studio", "1 Bedroom", "2 Bedroom", "3 Bedroom", "Penthouse", "Shop", "Office", "Warehouse"]
AMENITIES = ["Parking", "Lift", "Security", "Power Backup", "Gym", "Swimming Pool", "Central AC", "CCTV"]
MAINTENANCE_CATEGORIES = {
	"Plumbing": "High",
	"Electrical": "High",
	"HVAC": "Medium",
	"Carpentry": "Low",
	"Painting": "Low",
	"Appliance": "Medium",
	"Pest Control": "Medium",
	"Cleaning": "Low",
	"Security": "Urgent",
	"Other": "Medium",
}


def get_custom_fields() -> dict:
	"""Fields PropertyPro adds to ERPNext's Sales Invoice."""
	ro = {"read_only": 1, "no_copy": 1}
	return {
		"Sales Invoice": [
			{
				"fieldname": "property_pro_section",
				"fieldtype": "Section Break",
				"label": "Property",
				"insert_after": "remarks",
				"collapsible": 1,
				"collapsible_depends_on": "lease_contract",
			},
			{
				"fieldname": "lease_contract",
				"fieldtype": "Link",
				"label": "Lease Contract",
				"options": "Lease Contract",
				"insert_after": "property_pro_section",
				"in_standard_filter": 1,
				"search_index": 1,
				**ro,
			},
			{
				"fieldname": "property",
				"fieldtype": "Link",
				"label": "Property",
				"options": "Property",
				"insert_after": "lease_contract",
				"in_standard_filter": 1,
				**ro,
			},
			{
				"fieldname": "property_unit",
				"fieldtype": "Link",
				"label": "Property Unit",
				"options": "Property Unit",
				"insert_after": "property",
				**ro,
			},
			{
				"fieldname": "property_pro_column",
				"fieldtype": "Column Break",
				"insert_after": "property_unit",
			},
			{
				"fieldname": "rent_period_start",
				"fieldtype": "Date",
				"label": "Rent Period From",
				"insert_after": "property_pro_column",
				**ro,
			},
			{
				"fieldname": "rent_period_end",
				"fieldtype": "Date",
				"label": "Rent Period To",
				"insert_after": "rent_period_start",
				**ro,
			},
			{
				"fieldname": "is_late_fee",
				"fieldtype": "Check",
				"label": "Late Fee Invoice",
				"insert_after": "rent_period_end",
				**ro,
			},
			{
				"fieldname": "maintenance_request",
				"fieldtype": "Link",
				"label": "Maintenance Request",
				"options": "Maintenance Request",
				"insert_after": "is_late_fee",
				**ro,
			},
		]
	}


def after_install():
	create_roles()
	create_masters()
	create_custom_fields(get_custom_fields(), update=True)
	setup_settings()
	frappe.db.commit()
	print(_("PropertyPro installed. Open /desk/propertypro to get started."))


def after_migrate():
	create_custom_fields(get_custom_fields(), update=True)


def before_tests():
	frappe.clear_cache()
	after_install()


def before_uninstall():
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			frappe.db.delete("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})
		frappe.clear_cache(doctype=doctype)


def create_roles():
	for role, desk_access in ROLES.items():
		if frappe.db.exists("Role", role):
			frappe.db.set_value("Role", role, "desk_access", desk_access)
			continue
		frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
			ignore_permissions=True
		)


def create_masters():
	for name in UNIT_TYPES:
		if not frappe.db.exists("Unit Type", name):
			frappe.get_doc({"doctype": "Unit Type", "unit_type_name": name}).insert(ignore_permissions=True)
	for name in AMENITIES:
		if not frappe.db.exists("Amenity", name):
			frappe.get_doc({"doctype": "Amenity", "amenity_name": name}).insert(ignore_permissions=True)
	for name, priority in MAINTENANCE_CATEGORIES.items():
		if not frappe.db.exists("Maintenance Category", name):
			frappe.get_doc(
				{"doctype": "Maintenance Category", "category_name": name, "default_priority": priority}
			).insert(ignore_permissions=True)


def setup_settings():
	"""Fill sensible defaults. Items and accounts are created only if ERPNext already has a company.

	On a brand new site (ERPNext setup wizard not done yet) this simply skips that part; the
	"Create Default Items & Accounts" button in Property Settings does it later.
	"""
	settings = frappe.get_single("Property Settings")
	for df in settings.meta.fields:
		if df.default and settings.get(df.fieldname) in (None, ""):
			settings.set(df.fieldname, df.default)
	company = settings.company or frappe.db.get_single_value("Global Defaults", "default_company")
	if not company:
		company = frappe.db.get_value("Company", {}, "name")
	if company and not settings.company:
		settings.company = company
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)

	if settings.company:
		frappe.db.savepoint("pp_defaults")
		try:
			from property_pro.property_setup.doctype.property_settings.property_settings import (
				create_defaults,
			)

			create_defaults(settings.company)
		except Exception:
			frappe.db.rollback(save_point="pp_defaults")
			frappe.log_error(title="PropertyPro: could not create default items/accounts on install")

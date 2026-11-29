import frappe


def get_property_settings():
	return frappe.get_cached_doc("Property Settings")


def get_company_details(company: str | None = None) -> dict:
	"""Company header details for print formats."""
	company = company or frappe.db.get_single_value("Property Settings", "company")
	if not company or not frappe.db.exists("Company", company):
		return frappe._dict(
			company_name=frappe.db.get_single_value("Website Settings", "app_name") or "PropertyPro"
		)
	fields = ["company_name", "email", "phone_no", "website", "tax_id"]
	if frappe.get_meta("Company").has_field("company_logo"):
		fields.append("company_logo")
	return frappe._dict(frappe.db.get_value("Company", company, fields, as_dict=True) or {})

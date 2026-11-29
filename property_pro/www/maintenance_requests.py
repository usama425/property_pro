import frappe
from frappe import _

from property_pro.api import get_tenant_units
from property_pro.utils.permissions import get_tenant_for_user

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to see your maintenance requests."), frappe.PermissionError)
	context.show_sidebar = True
	context.title = _("Maintenance Requests")
	tenant = get_tenant_for_user()
	context.tenant = tenant
	context.allow_new = bool(
		frappe.db.get_single_value("Property Settings", "allow_tenant_maintenance_requests")
	)
	context.units = get_tenant_units(tenant) if tenant else []
	context.categories = frappe.get_all("Maintenance Category", pluck="name", order_by="name asc")
	context.requests = (
		frappe.get_all(
			"Maintenance Request",
			filters={"tenant": tenant},
			fields=[
				"name",
				"subject",
				"property_unit",
				"status",
				"priority",
				"reported_on",
				"resolved_on",
				"resolution_notes",
				"tenant_rating",
			],
			order_by="reported_on desc",
			limit=100,
		)
		if tenant
		else []
	)
	return context

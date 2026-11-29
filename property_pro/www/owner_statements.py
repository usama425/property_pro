import frappe
from frappe import _

from property_pro.api import get_owner_dashboard
from property_pro.utils.permissions import get_owner_for_user

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to see your statements."), frappe.PermissionError)
	context.show_sidebar = True
	context.title = _("Owner Statements")
	owner = get_owner_for_user()
	context.property_owner = owner
	context.owner_name = frappe.db.get_value("Property Owner", owner, "owner_name") if owner else None
	data = get_owner_dashboard(owner) if owner else {"properties": [], "statements": []}
	context.properties = data["properties"]
	context.statements = data["statements"]
	return context

import frappe
from frappe import _


def get_settings():
	return frappe.get_cached_doc("Property Settings")


def require_setting(fieldname: str, settings=None):
	"""Return a Property Settings value or stop with a clear message that links to the settings page."""
	settings = settings or get_settings()
	value = settings.get(fieldname)
	if not value:
		label = frappe.get_meta("Property Settings").get_label(fieldname)
		frappe.throw(
			_("Set {0} in {1} first.").format(
				frappe.bold(_(label)),
				'<a href="/desk/property-settings">{0}</a>'.format(_("Property Settings")),
			),
			title=_("Setup Required"),
		)
	return value


def get_company(doc=None) -> str:
	company = (
		(doc and doc.get("company")) or get_settings().company or frappe.defaults.get_user_default("Company")
	)
	if not company:
		company = frappe.db.get_single_value("Global Defaults", "default_company")
	if not company:
		frappe.throw(
			_("Select a Company in {0}.").format('<a href="/desk/property-settings">Property Settings</a>'),
			title=_("Setup Required"),
		)
	return company

import frappe
from frappe import _


def invite_portal_user(doc, role: str, full_name: str) -> str:
	"""Create (or reuse) a website user with a portal role and link it to the Tenant / Property Owner record."""
	if doc.user:
		frappe.throw(_("A portal login already exists: {0}").format(doc.user))
	if not doc.email:
		frappe.throw(_("Add an email address before sending a portal invite."))

	can_email = bool(frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}))
	if frappe.db.exists("User", doc.email):
		user = frappe.get_doc("User", doc.email)
	else:
		first, _sep, last = (full_name or doc.email).partition(" ")
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": doc.email,
				"first_name": first,
				"last_name": last,
				"mobile_no": doc.get("mobile_no"),
				"user_type": "Website User",
				# Without an outgoing email account the welcome mail would make the whole invite fail.
				"send_welcome_email": int(can_email),
			}
		)
		user.flags.ignore_permissions = True
		user.insert()
	user.add_roles(role)
	doc.db_set("user", user.name)
	if not can_email:
		frappe.msgprint(
			_(
				"Portal user {0} created, but no outgoing email account is set up, so no welcome email was sent. "
				"Set a password from the User record or configure email and send a reset link."
			).format(frappe.bold(user.name)),
			indicator="orange",
		)
	return user.name


def get_portal_tenant():
	from property_pro.utils.permissions import get_tenant_for_user

	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to continue."), frappe.PermissionError)
	tenant = get_tenant_for_user()
	if not tenant:
		frappe.throw(
			_("Your login is not linked to a tenant record. Please contact the property office."),
			frappe.PermissionError,
		)
	return tenant


def get_portal_owner():
	from property_pro.utils.permissions import get_owner_for_user

	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to continue."), frappe.PermissionError)
	owner = get_owner_for_user()
	if not owner:
		frappe.throw(_("Your login is not linked to a property owner record."), frappe.PermissionError)
	return owner

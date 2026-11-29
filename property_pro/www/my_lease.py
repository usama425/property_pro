import frappe
from frappe import _
from frappe.utils import nowdate

from property_pro.utils.permissions import get_tenant_for_user

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to see your lease."), frappe.PermissionError)
	context.show_sidebar = True
	context.title = _("My Lease")
	tenant = get_tenant_for_user()
	context.tenant = tenant
	context.leases = []
	if not tenant:
		return context

	leases = frappe.get_all(
		"Lease Contract",
		filters={"tenant": tenant, "docstatus": 1},
		fields=[
			"name",
			"property_unit",
			"property_name",
			"start_date",
			"end_date",
			"termination_date",
			"status",
			"monthly_rent",
			"billing_frequency",
			"security_deposit_amount",
			"deposit_received",
			"total_outstanding",
		],
		order_by="start_date desc",
	)
	for lease in leases:
		lease.schedule = frappe.get_all(
			"Lease Rent Schedule",
			filters={"parent": lease.name, "parenttype": "Lease Contract", "status": ("!=", "Cancelled")},
			fields=[
				"period_start",
				"period_end",
				"due_date",
				"total_amount",
				"status",
				"sales_invoice",
				"outstanding_amount",
			],
			order_by="idx asc",
		)
		invoices = [r.sales_invoice for r in lease.schedule if r.sales_invoice]
		submitted = (
			set(
				frappe.get_all(
					"Sales Invoice", filters={"name": ("in", invoices), "docstatus": 1}, pluck="name"
				)
			)
			if invoices
			else set()
		)
		for row in lease.schedule:
			row.can_download = row.sales_invoice in submitted
		lease.is_current = (
			lease.status in ("Active", "Renewed", "Terminated") and str(lease.end_date) >= nowdate()
		)
	context.leases = leases
	return context

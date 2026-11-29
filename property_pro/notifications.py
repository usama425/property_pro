"""Emails sent by PropertyPro. Every sender is best-effort: a mail problem never blocks the business action."""

import frappe
from frappe import _
from frappe.utils import fmt_money, formatdate, get_url

from property_pro.utils.settings import get_settings


def _send(recipients, subject: str, template: str, args: dict, attachments=None, reference=None):
	recipients = [r for r in (recipients if isinstance(recipients, list) else [recipients]) if r]
	if not recipients:
		return
	try:
		frappe.sendmail(
			recipients=recipients,
			subject=subject,
			template=template,
			args=args,
			attachments=attachments,
			reference_doctype=reference.doctype if reference else None,
			reference_name=reference.name if reference else None,
			now=False,
		)
	except Exception:
		frappe.log_error(title=f"PropertyPro: email '{subject}' failed")


def _company_name(company: str | None) -> str:
	return company or frappe.db.get_single_value("Website Settings", "app_name") or "PropertyPro"


def send_rent_invoice(lease, invoice):
	if not get_settings().email_invoice_to_tenant:
		return
	email = frappe.db.get_value("Tenant", lease.tenant, "email")
	if not email:
		return
	attachments = None
	try:
		attachments = [frappe.attach_print("Sales Invoice", invoice.name, file_name=invoice.name)]
	except Exception:
		frappe.log_error(title=f"PropertyPro: could not attach PDF for {invoice.name}")
	_send(
		email,
		_("Rent invoice {0} for {1}").format(invoice.name, lease.property_unit),
		"rent_invoice",
		{
			"tenant_name": lease.tenant_name,
			"unit": lease.property_unit,
			"property_name": lease.property_name,
			"invoice": invoice.name,
			"period": f"{formatdate(invoice.get('rent_period_start'))} - {formatdate(invoice.get('rent_period_end'))}",
			"amount": fmt_money(invoice.grand_total, currency=invoice.currency),
			"due_date": formatdate(invoice.due_date),
			"portal_link": get_url("/my-lease"),
			"company": _company_name(lease.company),
		},
		attachments=attachments,
		reference=invoice,
	)


def send_renewal_alert(lease):
	settings = get_settings()
	recipients = [settings.manager_email, frappe.db.get_value("Tenant", lease.tenant, "email")]
	_send(
		recipients,
		_("Lease {0} for {1} ends on {2}").format(
			lease.name, lease.property_unit, formatdate(lease.end_date)
		),
		"lease_renewal",
		{
			"tenant_name": lease.tenant_name,
			"unit": lease.property_unit,
			"property_name": lease.property_name,
			"end_date": formatdate(lease.end_date),
			"lease": lease.name,
			"lease_link": get_url(f"/desk/lease-contract/{lease.name}"),
			"company": _company_name(lease.company),
		},
		reference=lease,
	)


def notify_maintenance_update(request):
	if not request.tenant or request.status not in ("Assigned", "In Progress", "Resolved", "Cancelled"):
		return
	email = frappe.db.get_value("Tenant", request.tenant, "email")
	_send(
		email,
		_("Maintenance request {0}: {1}").format(request.name, _(request.status)),
		"maintenance_update",
		{
			"tenant_name": request.tenant_name,
			"request": request.name,
			"subject": request.subject,
			"status": _(request.status),
			"notes": request.resolution_notes,
			"portal_link": get_url("/maintenance-requests"),
			"company": _company_name(get_settings().company),
		},
		reference=request,
	)


def send_sla_breach_alert(requests: list[str]):
	email = get_settings().manager_email
	if not email:
		return
	rows = frappe.get_all(
		"Maintenance Request",
		filters={"name": ("in", requests)},
		fields=["name", "subject", "property_unit", "priority", "assigned_to", "due_by"],
	)
	_send(
		email,
		_("{0} maintenance request(s) breached SLA").format(len(rows)),
		"maintenance_sla_breach",
		{"rows": rows, "base_url": get_url(), "company": _company_name(get_settings().company)},
	)

"""Keeps lease rent schedules in step with ERPNext Sales Invoices, Payment Entries and Journal Entries."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate

from property_pro.utils.schedule import schedule_status
from property_pro.utils.settings import get_settings

# Lease Contract rows link to Sales Invoices. Without this, ERPNext would refuse to cancel a rent
# invoice because a submitted lease "links" to it; we unlink the row ourselves instead.
IGNORE_ON_INVOICE_CANCEL = ("Lease Contract",)


# ---------------------------------------------------------------- status sync
def refresh_rows_for_invoices(invoices):
	"""Recompute status and outstanding for every rent row billed by these invoices."""
	invoices = [i for i in set(invoices or []) if i]
	if not invoices:
		return
	rows = frappe.get_all(
		"Lease Rent Schedule",
		filters={"sales_invoice": ("in", invoices), "parenttype": "Lease Contract"},
		fields=["name", "parent", "sales_invoice"],
	)
	if not rows:
		return
	info = {
		d.name: d
		for d in frappe.get_all(
			"Sales Invoice",
			filters={"name": ("in", [r.sales_invoice for r in rows])},
			fields=["name", "docstatus", "grand_total", "outstanding_amount", "due_date"],
		)
	}
	today = nowdate()
	for row in rows:
		si = info.get(row.sales_invoice)
		if not si or si.docstatus == 2:
			continue
		frappe.db.set_value(
			"Lease Rent Schedule",
			row.name,
			{
				"status": schedule_status(
					si.docstatus, si.grand_total, si.outstanding_amount, si.due_date, today
				),
				"outstanding_amount": flt(si.outstanding_amount if si.docstatus == 1 else si.grand_total),
			},
			update_modified=False,
		)
	for lease in {r.parent for r in rows}:
		refresh_lease_totals(lease)


def refresh_lease_totals(lease: str):
	totals = frappe.db.sql(
		"""
		select
			coalesce(sum(case when sales_invoice is not null and sales_invoice != '' then total_amount else 0 end), 0),
			coalesce(sum(case when status != 'Cancelled' then outstanding_amount else 0 end), 0)
		from `tabLease Rent Schedule`
		where parent = %s and parenttype = 'Lease Contract'
		""",
		lease,
	)[0]
	frappe.db.set_value(
		"Lease Contract",
		lease,
		{"total_invoiced": flt(totals[0]), "total_outstanding": flt(totals[1])},
		update_modified=False,
	)


def unlink_invoice(invoice: str):
	"""Free rent rows (and late-fee / maintenance links) when an invoice is cancelled or deleted."""
	rows = frappe.get_all(
		"Lease Rent Schedule", filters={"sales_invoice": invoice}, fields=["name", "parent", "status"]
	)
	for row in rows:
		frappe.db.set_value(
			"Lease Rent Schedule",
			row.name,
			{
				"sales_invoice": None,
				"outstanding_amount": 0,
				"status": "Cancelled" if row.status == "Cancelled" else "Not Billed",
			},
			update_modified=False,
		)
	late = frappe.get_all(
		"Lease Rent Schedule", filters={"late_fee_invoice": invoice}, fields=["name", "parent"]
	)
	for row in late:
		frappe.db.set_value("Lease Rent Schedule", row.name, "late_fee_invoice", None, update_modified=False)
	frappe.db.set_value("Maintenance Request", {"tenant_invoice": invoice}, "tenant_invoice", None)
	for lease in {r.parent for r in rows + late}:
		refresh_lease_totals(lease)


# ---------------------------------------------------------------- doc events
def on_sales_invoice_change(doc, method=None):
	if doc.get("lease_contract") or doc.get("is_return"):
		refresh_rows_for_invoices([doc.name, doc.get("return_against")])


def on_sales_invoice_cancel(doc, method=None):
	# ERPNext's own on_cancel resets ignore_linked_doctypes, so extend it here (doc_events run after the controller).
	doc.ignore_linked_doctypes = tuple(doc.get("ignore_linked_doctypes") or ()) + IGNORE_ON_INVOICE_CANCEL
	unlink_invoice(doc.name)
	if doc.get("is_return") and doc.get("return_against"):
		refresh_rows_for_invoices([doc.return_against])


def on_sales_invoice_trash(doc, method=None):
	unlink_invoice(doc.name)


def on_payment_entry_change(doc, method=None):
	refresh_rows_for_invoices(
		[r.reference_name for r in doc.get("references") or [] if r.reference_doctype == "Sales Invoice"]
	)


def on_journal_entry_change(doc, method=None):
	refresh_rows_for_invoices(
		[a.reference_name for a in doc.get("accounts") or [] if a.reference_type == "Sales Invoice"]
	)


# ---------------------------------------------------------------- billing runs
def get_billable_rows(lease, on_date=None) -> list:
	"""Unbilled rows whose due date falls within the 'raise invoice N days before' window."""
	horizon = getdate(add_days(on_date or nowdate(), int(get_settings().invoice_days_before or 0)))
	return [
		row
		for row in lease.rent_schedule
		if row.status == "Not Billed" and not row.sales_invoice and getdate(row.due_date) <= horizon
	]


def bill_due_rows(lease, raise_errors=False) -> list[str]:
	"""Invoice every due row of a lease. Each invoice is isolated in a savepoint so one failure can't undo the others."""
	from property_pro.notifications import send_rent_invoice
	from property_pro.utils.erpnext import create_rent_invoice

	created = []
	for row in get_billable_rows(lease):
		frappe.db.savepoint("pp_rent_invoice")
		try:
			si = create_rent_invoice(lease, row)
		except Exception:
			frappe.db.rollback(save_point="pp_rent_invoice")
			if raise_errors:
				raise
			frappe.log_error(title=f"PropertyPro: rent invoice failed for {lease.name} row {row.idx}")
			continue
		created.append(si.name)
		if si.docstatus == 1:
			send_rent_invoice(lease, si)
	if created:
		refresh_rows_for_invoices(created)  # also refreshes the lease totals
	return created


def bill_lease(lease_name: str) -> list[str]:
	lease = frappe.get_doc("Lease Contract", lease_name)
	if lease.docstatus != 1 or lease.status not in ("Active", "Expired", "Terminated", "Renewed"):
		frappe.throw(_("Only submitted leases can be invoiced."))
	return bill_due_rows(lease, raise_errors=True)

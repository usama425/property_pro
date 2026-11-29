"""Scheduled jobs (see scheduler_events in hooks.py).

Every job processes one lease or record at a time and commits as it goes, so a single bad record is
logged and skipped instead of stopping the whole run.
"""

import frappe
from frappe.utils import add_days, getdate, now_datetime, nowdate

from property_pro.utils.billing import bill_due_rows, refresh_rows_for_invoices
from property_pro.utils.occupancy import refresh_unit_status
from property_pro.utils.schedule import calculate_late_fee
from property_pro.utils.settings import get_settings

BILLABLE_STATUSES = ("Active", "Renewed", "Terminated")


def _settings_ready() -> bool:
	settings = get_settings()
	return bool(settings.company and settings.rent_item)


def _run_safely(title: str, fn, *args):
	try:
		fn(*args)
		frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=title)


def generate_rent_invoices():
	"""Raise Sales Invoices for rent periods falling due within the configured window."""
	if not _settings_ready():
		return
	horizon = add_days(nowdate(), int(get_settings().invoice_days_before or 0))
	leases = frappe.db.sql_list(
		"""
		select distinct lc.name
		from `tabLease Contract` lc
		join `tabLease Rent Schedule` rs on rs.parent = lc.name and rs.parenttype = 'Lease Contract'
		where lc.docstatus = 1 and lc.status in %(statuses)s
			and rs.status = 'Not Billed' and coalesce(rs.sales_invoice, '') = '' and rs.due_date <= %(horizon)s
		""",
		{"statuses": BILLABLE_STATUSES, "horizon": horizon},
	)
	for name in leases:
		_run_safely(
			f"PropertyPro: rent invoicing failed for {name}",
			lambda n=name: bill_due_rows(frappe.get_doc("Lease Contract", n)),
		)


def sync_rent_schedule_status():
	"""Daily refresh so rows turn Overdue without waiting for a payment event."""
	invoices = frappe.db.sql_list(
		"""
		select rs.sales_invoice from `tabLease Rent Schedule` rs
		where rs.parenttype = 'Lease Contract' and coalesce(rs.sales_invoice, '') != ''
			and rs.status in ('Unpaid', 'Partly Paid', 'Overdue')
		"""
	)
	for start in range(0, len(invoices), 200):
		_run_safely(
			"PropertyPro: rent status sync failed", refresh_rows_for_invoices, invoices[start : start + 200]
		)


def apply_late_fees():
	"""One late-fee invoice per overdue rent period once the grace period has passed."""
	if not (_settings_ready() and get_settings().late_fee_item):
		return
	rows = frappe.db.sql(
		"""
		select rs.name, rs.parent, rs.outstanding_amount, rs.due_date, coalesce(lc.grace_days, 0) as grace_days
		from `tabLease Rent Schedule` rs
		join `tabLease Contract` lc on lc.name = rs.parent
		join `tabSales Invoice` si on si.name = rs.sales_invoice and si.docstatus = 1
		where rs.parenttype = 'Lease Contract' and lc.docstatus = 1
			and rs.status in ('Overdue', 'Partly Paid', 'Unpaid') and rs.outstanding_amount > 0
			and coalesce(rs.late_fee_invoice, '') = '' and coalesce(lc.late_fee_value, 0) > 0
			and rs.due_date < %(today)s
		""",
		{"today": nowdate()},
		as_dict=True,
	)
	today = getdate(nowdate())
	for row in rows:
		if getdate(add_days(row.due_date, int(row.grace_days))) >= today:
			continue
		_run_safely(f"PropertyPro: late fee failed for {row.parent}", _apply_late_fee, row)


def _apply_late_fee(row):
	from property_pro.utils.erpnext import create_late_fee_invoice

	lease = frappe.get_doc("Lease Contract", row.parent)
	schedule_row = next((r for r in lease.rent_schedule if r.name == row.name), None)
	amount = calculate_late_fee(row.outstanding_amount, lease.late_fee_type, lease.late_fee_value)
	if schedule_row and amount > 0:
		create_late_fee_invoice(lease, schedule_row, amount)


def update_lease_statuses():
	"""Expire finished leases and refresh unit occupancy for leases starting or ending around today."""
	today = getdate(nowdate())
	expired = frappe.get_all(
		"Lease Contract",
		filters={"docstatus": 1, "status": "Active", "end_date": ("<", today)},
		fields=["name", "property_unit"],
	)
	for lease in expired:
		frappe.db.set_value("Lease Contract", lease.name, "status", "Expired")

	units = {lease.property_unit for lease in expired}
	units.update(
		frappe.db.sql_list(
			"""
			select property_unit from `tabLease Contract`
			where docstatus = 1 and (
				start_date = %(today)s
				or end_date = %(yesterday)s
				or termination_date = %(yesterday)s
			)
			""",
			{"today": today, "yesterday": add_days(today, -1)},
		)
	)
	for unit in units:
		_run_safely(f"PropertyPro: unit status refresh failed for {unit}", refresh_unit_status, unit)
	frappe.db.commit()


def send_renewal_alerts():
	from property_pro.notifications import send_renewal_alert

	days = int(get_settings().renewal_alert_days or 0)
	if days <= 0:
		return
	leases = frappe.db.sql_list(
		"""
		select lc.name from `tabLease Contract` lc
		where lc.docstatus = 1 and lc.status = 'Active' and lc.renewal_alert_sent = 0
			and lc.end_date between %(today)s and %(until)s
			and not exists (
				select 1 from `tabLease Contract` r where r.renewed_from = lc.name and r.docstatus < 2
			)
		""",
		{"today": nowdate(), "until": add_days(nowdate(), days)},
	)
	for name in leases:
		_run_safely(f"PropertyPro: renewal alert failed for {name}", _send_renewal, name, send_renewal_alert)


def _send_renewal(name, send):
	lease = frappe.get_doc("Lease Contract", name)
	send(lease)
	frappe.db.set_value("Lease Contract", name, "renewal_alert_sent", 1, update_modified=False)
	lease.add_comment("Info", frappe._("Renewal alert sent; the lease ends on {0}.").format(lease.end_date))


def flag_overdue_maintenance():
	from property_pro.notifications import send_sla_breach_alert

	breached = frappe.get_all(
		"Maintenance Request",
		filters={
			"status": ("in", ("Open", "Assigned", "In Progress", "On Hold")),
			"is_overdue": 0,
			"due_by": ("<", now_datetime()),
		},
		pluck="name",
	)
	for name in breached:
		frappe.db.set_value("Maintenance Request", name, "is_overdue", 1, update_modified=False)
	if breached:
		frappe.db.commit()
		try:
			send_sla_breach_alert(breached)
		except Exception:
			frappe.log_error(title="PropertyPro: SLA breach alert failed")

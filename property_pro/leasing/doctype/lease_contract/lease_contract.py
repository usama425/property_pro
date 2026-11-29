# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from property_pro.utils.billing import (
	bill_due_rows,
	bill_lease,
	refresh_lease_totals,
	refresh_rows_for_invoices,
)
from property_pro.utils.erpnext import ensure_customer
from property_pro.utils.occupancy import is_unit_free, refresh_unit_status
from property_pro.utils.schedule import build_rent_schedule, escalated_rent, lease_duration_months
from property_pro.utils.settings import get_settings


def get_deposit_balance(lease: str) -> float:
	"""Deposit currently held: submitted receipts minus submitted refunds (gross)."""
	rows = frappe.db.sql(
		"""
		select transaction_type, coalesce(sum(amount), 0)
		from `tabSecurity Deposit`
		where lease_contract = %s and docstatus = 1
		group by transaction_type
		""",
		lease,
	)
	totals = dict(rows)
	return flt(totals.get("Receipt")) - flt(totals.get("Refund"))


def update_deposit_held(lease: str):
	frappe.db.set_value(
		"Lease Contract", lease, "deposit_received", get_deposit_balance(lease), update_modified=False
	)


class LeaseContract(Document):
	def validate(self):
		self.set_defaults()
		self.validate_dates()
		self.validate_parties()
		self.validate_amounts()
		self.validate_overlap()
		if self.docstatus == 0:
			self.status = "Draft"
			self.build_schedule()

	# ------------------------------------------------------------ validation
	def set_defaults(self):
		settings = get_settings()
		self.company = self.company or settings.company
		if self.is_new() and not self.late_fee_type:
			self.late_fee_type = settings.default_late_fee_type
			self.late_fee_value = self.late_fee_value or settings.default_late_fee_value
			self.grace_days = self.grace_days or settings.default_grace_days
		self.lease_months = (
			lease_duration_months(self.start_date, self.end_date) if self.start_date and self.end_date else 0
		)

	def validate_dates(self):
		if getdate(self.end_date) <= getdate(self.start_date):
			frappe.throw(_("End Date must be after Start Date."))
		if self.renewed_from:
			previous_end = frappe.db.get_value("Lease Contract", self.renewed_from, "end_date")
			if previous_end and getdate(self.start_date) <= getdate(previous_end):
				frappe.throw(
					_("A renewal must start after the previous lease ends ({0}).").format(previous_end)
				)

	def validate_parties(self):
		if frappe.db.get_value("Tenant", self.tenant, "status") == "Blacklisted":
			frappe.throw(_("Tenant {0} is blacklisted.").format(frappe.bold(self.tenant_name or self.tenant)))
		if frappe.db.get_value("Property", self.property, "status") == "Inactive":
			frappe.throw(
				_("Property {0} is inactive.").format(frappe.bold(self.property_name or self.property))
			)

	def validate_amounts(self):
		if flt(self.monthly_rent) <= 0:
			frappe.throw(_("Monthly Rent must be greater than zero."))
		if (
			flt(self.escalation_percent) < 0
			or flt(self.late_fee_value) < 0
			or flt(self.security_deposit_amount) < 0
		):
			frappe.throw(_("Escalation, late fee and deposit cannot be negative."))
		if self.late_fee_type == "Percentage" and flt(self.late_fee_value) > 100:
			frappe.throw(_("A percentage late fee cannot exceed 100%."))
		for charge in self.charges:
			if flt(charge.amount) <= 0:
				frappe.throw(_("Row {0}: charge amount must be greater than zero.").format(charge.idx))

	def validate_overlap(self):
		clash = is_unit_free(self.property_unit, self.start_date, self.end_date, exclude=self.name)
		if clash:
			frappe.throw(
				_("Unit {0} is already leased under {1} for an overlapping period.").format(
					frappe.bold(self.property_unit), frappe.bold(clash)
				),
				title=_("Unit Not Available"),
			)

	# ------------------------------------------------------------ schedule
	def monthly_charges(self) -> float:
		return sum(flt(c.amount) for c in self.charges)

	def build_schedule(self):
		"""Regenerate the rent schedule while the lease is a draft."""
		precision = self.precision("total_amount", "rent_schedule") or 2
		rows = build_rent_schedule(
			self.start_date,
			self.end_date,
			self.monthly_rent,
			self.billing_frequency,
			self.escalation_percent,
			self.monthly_charges(),
			precision=precision,
		)
		self.set("rent_schedule", [])
		for row in rows:
			self.append("rent_schedule", {**row, "status": "Not Billed"})
		self.total_contract_value = flt(sum(r["total_amount"] for r in rows), precision)
		self.rent_per_period = rows[0]["total_amount"] if rows else 0

	# ------------------------------------------------------------ lifecycle
	def before_submit(self):
		if not self.rent_schedule:
			frappe.throw(_("The rent schedule is empty."))
		self.customer = ensure_customer(self.tenant)
		self.status = "Expired" if getdate(self.end_date) < getdate(nowdate()) else "Active"

	def on_submit(self):
		if self.renewed_from:
			frappe.db.set_value("Lease Contract", self.renewed_from, "status", "Renewed")
		refresh_unit_status(self.property_unit)
		self.bill_on_submit()

	def bill_on_submit(self):
		"""Invoice rows that are already due. Missing setup must not block the lease itself."""
		settings = get_settings()
		if not (settings.company and settings.rent_item):
			frappe.msgprint(
				_("Rent invoices will be raised once a Company and Rent Item are set in {0}.").format(
					'<a href="/desk/property-settings">Property Settings</a>'
				),
				indicator="orange",
			)
			return
		created = bill_due_rows(self)
		if created:
			frappe.msgprint(
				_("Raised {0} rent invoice(s): {1}").format(len(created), ", ".join(created)), alert=True
			)

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		if self.renewed_from:
			previous = frappe.db.get_value(
				"Lease Contract", self.renewed_from, ["end_date", "docstatus"], as_dict=True
			)
			if previous and previous.docstatus == 1:
				status = "Expired" if getdate(previous.end_date) < getdate(nowdate()) else "Active"
				frappe.db.set_value("Lease Contract", self.renewed_from, "status", status)
		refresh_unit_status(self.property_unit)

	def on_trash(self):
		if self.docstatus == 0 and frappe.db.exists(
			"Lease Contract", {"renewed_from": self.name, "docstatus": 1}
		):
			frappe.throw(_("This lease has a submitted renewal."))

	# ------------------------------------------------------------ actions
	@frappe.whitelist()
	def create_due_invoices(self):
		frappe.has_permission("Sales Invoice", "create", throw=True)
		return bill_lease(self.name)

	@frappe.whitelist()
	def refresh_billing_status(self):
		refresh_rows_for_invoices([r.sales_invoice for r in self.rent_schedule if r.sales_invoice])
		refresh_lease_totals(self.name)
		update_deposit_held(self.name)

	@frappe.whitelist()
	def make_renewal(self, months: int | None = None):
		"""Draft a renewal that starts the day after this lease ends, with the escalation applied."""
		if self.docstatus != 1 or self.status not in ("Active", "Expired"):
			frappe.throw(_("Only active or expired leases can be renewed."))
		existing = frappe.db.get_value("Lease Contract", {"renewed_from": self.name, "docstatus": ("<", 2)})
		if existing:
			return existing

		months = int(months or self.lease_months or 12)
		start = add_days(self.end_date, 1)
		renewal = frappe.copy_doc(self)
		renewal.update(
			{
				"renewed_from": self.name,
				"start_date": start,
				"end_date": add_days(add_months(start, months), -1),
				# The new lease starts at the rent reached at the end of this one, plus one more escalation step.
				"monthly_rent": flt(
					escalated_rent(self.monthly_rent, self.escalation_percent, self.start_date, self.end_date)
					* (1 + flt(self.escalation_percent) / 100),
					2,
				),
				"status": "Draft",
				"renewal_alert_sent": 0,
				"termination_date": None,
			}
		)
		renewal.set("rent_schedule", [])
		renewal.insert()
		return renewal.name


@frappe.whitelist()
def get_deposit_summary(lease: str) -> dict:
	doc = frappe.get_doc("Lease Contract", lease)
	doc.check_permission("read")
	return {"required": flt(doc.security_deposit_amount), "held": get_deposit_balance(lease)}

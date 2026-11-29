# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

from property_pro.leasing.doctype.lease_contract.lease_contract import get_deposit_balance
from property_pro.utils.billing import refresh_lease_totals
from property_pro.utils.occupancy import refresh_unit_status
from property_pro.utils.schedule import build_rent_schedule, prorate_row

ROW_FIELDS = ("period_start", "period_end", "rent_amount", "charges_amount", "total_amount")


class LeaseTermination(Document):
	def validate(self):
		lease = frappe.get_doc("Lease Contract", self.lease_contract)
		if lease.docstatus != 1 or lease.status not in ("Active", "Expired"):
			frappe.throw(_("Only an active or expired lease can be terminated."))
		if not getdate(lease.start_date) <= getdate(self.termination_date) <= getdate(lease.end_date):
			frappe.throw(
				_("Termination Date must fall within the lease ({0} to {1}).").format(
					lease.start_date, lease.end_date
				)
			)
		if self.notice_date and getdate(self.notice_date) > getdate(self.termination_date):
			frappe.throw(_("Notice date cannot be after the termination date."))
		other = frappe.db.get_value(
			"Lease Termination",
			{"lease_contract": self.lease_contract, "docstatus": 1, "name": ("!=", self.name)},
		)
		if other:
			frappe.throw(_("Lease {0} is already terminated by {1}.").format(self.lease_contract, other))

	def on_submit(self):
		lease = frappe.get_doc("Lease Contract", self.lease_contract)
		lease.db_set({"status": "Terminated", "termination_date": self.termination_date})
		if self.cancel_unbilled_rows:
			self.db_set("unbilled_rows_cancelled", self.trim_schedule(lease))
		if self.create_deposit_refund:
			self.prepare_deposit_refund(lease)
		refresh_lease_totals(lease.name)
		refresh_unit_status(lease.property_unit)

	def trim_schedule(self, lease) -> int:
		"""Cancel unbilled periods after the termination date and prorate the period it falls in."""
		end, cancelled = getdate(self.termination_date), 0
		for row in lease.rent_schedule:
			if row.sales_invoice or row.status != "Not Billed":
				continue
			if getdate(row.period_start) > end:
				frappe.db.set_value(
					"Lease Rent Schedule", row.name, "status", "Cancelled", update_modified=False
				)
				cancelled += 1
			elif getdate(row.period_end) > end:
				short = prorate_row(row.as_dict(), end, lease.precision("total_amount", "rent_schedule") or 2)
				frappe.db.set_value(
					"Lease Rent Schedule", row.name, {f: short[f] for f in ROW_FIELDS}, update_modified=False
				)
		return cancelled

	def prepare_deposit_refund(self, lease):
		held = get_deposit_balance(lease.name)
		if held <= 0:
			return
		mode = frappe.db.get_value("Mode of Payment", {"type": "Cash", "enabled": 1}) or frappe.db.get_value(
			"Mode of Payment", {"enabled": 1}
		)
		if not mode:
			frappe.msgprint(
				_("No Mode of Payment found, so the deposit refund was not prepared."), indicator="orange"
			)
			return
		refund = frappe.get_doc(
			{
				"doctype": "Security Deposit",
				"lease_contract": lease.name,
				"transaction_type": "Refund",
				"posting_date": max(getdate(self.termination_date), getdate(nowdate())),
				"mode_of_payment": mode,
				"amount": held,
				"remarks": _("Prepared by lease termination {0}. Add deductions before submitting.").format(
					self.name
				),
			}
		)
		refund.insert()
		self.db_set("security_deposit_refund", refund.name)
		frappe.msgprint(
			_("Draft deposit refund {0} created for review.").format(
				frappe.utils.get_link_to_form("Security Deposit", refund.name)
			),
			alert=True,
		)

	def on_cancel(self):
		lease = frappe.get_doc("Lease Contract", self.lease_contract)
		status = "Expired" if getdate(lease.end_date) < getdate(nowdate()) else "Active"
		lease.db_set({"status": status, "termination_date": None})
		self.restore_schedule(lease)
		self.remove_draft_refund()
		refresh_lease_totals(lease.name)
		refresh_unit_status(lease.property_unit)

	def restore_schedule(self, lease):
		"""Rebuild unbilled rows from the lease terms, undoing the cancellation and proration."""
		original = {
			getdate(r["period_start"]): r
			for r in build_rent_schedule(
				lease.start_date,
				lease.end_date,
				lease.monthly_rent,
				lease.billing_frequency,
				lease.escalation_percent,
				lease.monthly_charges(),
				precision=lease.precision("total_amount", "rent_schedule") or 2,
			)
		}
		for row in lease.rent_schedule:
			if row.sales_invoice or row.status not in ("Not Billed", "Cancelled"):
				continue
			source = original.get(getdate(row.period_start))
			if source:
				values = {f: source[f] for f in ROW_FIELDS}
				values["status"] = "Not Billed"
				frappe.db.set_value("Lease Rent Schedule", row.name, values, update_modified=False)

	def remove_draft_refund(self):
		refund = self.security_deposit_refund
		if refund and frappe.db.get_value("Security Deposit", refund, "docstatus") == 0:
			self.db_set("security_deposit_refund", None)
			frappe.delete_doc("Security Deposit", refund, ignore_permissions=True)

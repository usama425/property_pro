# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from property_pro.leasing.doctype.lease_contract.lease_contract import (
	get_deposit_balance,
	update_deposit_held,
)
from property_pro.utils.erpnext import (
	cancel_document,
	ensure_customer,
	get_mode_of_payment_account,
	make_journal_entry,
	validate_account,
)
from property_pro.utils.settings import get_company, require_setting


class SecurityDeposit(Document):
	def validate(self):
		lease = frappe.db.get_value(
			"Lease Contract", self.lease_contract, ["docstatus", "company"], as_dict=True
		)
		if not lease or lease.docstatus != 1:
			frappe.throw(_("Deposits can only be recorded against a submitted lease."))
		self.company = self.company or lease.company or get_company()
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be greater than zero."))

		self.balance_before = get_deposit_balance(self.lease_contract)
		if self.transaction_type == "Receipt":
			self.set("deductions", [])
			self.total_deductions = 0
			self.net_refund = 0
			self.warn_excess_receipt()
		else:
			self.validate_refund()

	def warn_excess_receipt(self):
		required = flt(frappe.db.get_value("Lease Contract", self.lease_contract, "security_deposit_amount"))
		if required and flt(self.balance_before) + flt(self.amount) > required:
			frappe.msgprint(
				_("The deposit held will exceed the {0} required by the lease.").format(
					frappe.format_value(required, {"fieldtype": "Currency"})
				),
				indicator="orange",
				alert=True,
			)

	def validate_refund(self):
		if flt(self.amount) > flt(self.balance_before):
			frappe.throw(
				_("Cannot release {0}. Only {1} is held for this lease.").format(
					frappe.format_value(self.amount, {"fieldtype": "Currency"}),
					frappe.format_value(self.balance_before, {"fieldtype": "Currency"}),
				)
			)
		for row in self.deductions:
			if flt(row.amount) <= 0:
				frappe.throw(_("Row {0}: deduction must be greater than zero.").format(row.idx))
		self.total_deductions = flt(
			sum(flt(r.amount) for r in self.deductions), self.precision("total_deductions")
		)
		if self.total_deductions > flt(self.amount):
			frappe.throw(_("Deductions cannot be more than the amount being released."))
		self.net_refund = flt(self.amount) - self.total_deductions

	def on_submit(self):
		self.db_set("journal_entry", self.make_journal_entry().name)
		update_deposit_held(self.lease_contract)

	def on_cancel(self):
		cancel_document("Journal Entry", self.journal_entry)
		update_deposit_held(self.lease_contract)

	def make_journal_entry(self):
		deposit_account = require_setting("security_deposit_account")
		validate_account(deposit_account, self.company, _("Security Deposit Account"))
		bank_account = get_mode_of_payment_account(self.mode_of_payment, self.company)
		if not bank_account:
			frappe.throw(
				_("Set a default account for {0} in company {1}.").format(self.mode_of_payment, self.company)
			)
		party = {"party_type": "Customer", "party": ensure_customer(self.tenant)}
		remark = _("Security deposit {0} for lease {1} ({2})").format(
			self.transaction_type.lower(), self.lease_contract, self.tenant_name
		)

		if self.transaction_type == "Receipt":
			lines = [
				{"account": bank_account, "debit": self.amount, **party},
				{"account": deposit_account, "credit": self.amount, **party},
			]
		else:
			lines = [
				{"account": deposit_account, "debit": self.amount, **party},
				{"account": bank_account, "credit": self.net_refund, **party},
			]
			if flt(self.total_deductions):
				deduction_account = require_setting("deposit_deduction_account")
				validate_account(deduction_account, self.company, _("Deduction Account"))
				lines.append({"account": deduction_account, "credit": self.total_deductions, **party})

		return make_journal_entry(
			self.company, self.posting_date, lines, remark, self.reference_no, self.reference_date
		)

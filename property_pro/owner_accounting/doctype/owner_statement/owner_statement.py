# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from property_pro.utils.erpnext import cancel_document, ensure_supplier, make_journal_entry, validate_account
from property_pro.utils.settings import get_company, require_setting


class OwnerStatement(Document):
	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date cannot be before From Date."))
		if (
			self.property
			and frappe.db.get_value("Property", self.property, "property_owner") != self.property_owner
		):
			frappe.throw(_("Property {0} does not belong to this owner.").format(self.property))
		self.company = self.company or get_company()
		if not self.income and not self.expenses:
			self.fetch_details()
		self.calculate_totals()

	# ------------------------------------------------------------ data
	def get_properties(self) -> list[str]:
		if self.property:
			return [self.property]
		return frappe.get_all("Property", filters={"property_owner": self.property_owner}, pluck="name")

	def get_collections(self, properties: list[str]) -> list[dict]:
		"""Rent collected through Payment Entries in the period, not yet settled in another statement."""
		return frappe.db.sql(
			"""
			select
				pe.name as payment_entry, pe.posting_date as payment_date,
				si.name as sales_invoice, si.customer, si.property, si.property_unit,
				per.allocated_amount as amount
			from `tabPayment Entry Reference` per
			join `tabPayment Entry` pe on pe.name = per.parent
			join `tabSales Invoice` si on si.name = per.reference_name
			where per.reference_doctype = 'Sales Invoice'
				and pe.docstatus = 1 and pe.payment_type = 'Receive'
				and pe.company = %(company)s
				and pe.posting_date between %(from_date)s and %(to_date)s
				and si.property in %(properties)s
				and coalesce(si.maintenance_request, '') = ''
				and not exists (
					select 1 from `tabOwner Statement Income` osi
					join `tabOwner Statement` os on os.name = osi.parent
					where os.docstatus = 1 and os.name != %(name)s
						and osi.payment_entry = pe.name and osi.sales_invoice = si.name
				)
			order by pe.posting_date, pe.name
			""",
			{
				"company": self.company,
				"from_date": self.from_date,
				"to_date": self.to_date,
				"properties": tuple(properties),
				"name": self.name or "",
			},
			as_dict=True,
		)

	def get_expenses(self, properties: list[str]) -> list[dict]:
		return frappe.db.sql(
			"""
			select name, property_unit, subject, date(resolved_on) as expense_date, total_cost
			from `tabMaintenance Request`
			where property in %(properties)s
				and cost_borne_by = 'Owner' and status in ('Resolved', 'Closed') and total_cost > 0
				and date(resolved_on) between %(from_date)s and %(to_date)s
				and coalesce(owner_statement, '') in ('', %(name)s)
			order by resolved_on
			""",
			{
				"properties": tuple(properties),
				"from_date": self.from_date,
				"to_date": self.to_date,
				"name": self.name or "",
			},
			as_dict=True,
		)

	@frappe.whitelist()
	def fetch_details(self):
		properties = self.get_properties()
		self.set("income", [])
		self.set("expenses", [])
		if not properties:
			return

		fees = {
			p.name: flt(p.management_fee_percent)
			for p in frappe.get_all(
				"Property", filters={"name": ("in", properties)}, fields=["name", "management_fee_percent"]
			)
		}
		tenants = {}
		for row in self.get_collections(properties):
			if row.customer not in tenants:
				tenants[row.customer] = frappe.db.get_value("Tenant", {"customer": row.customer}, "name")
			fee_percent = fees.get(row.property, 0)
			self.append(
				"income",
				{
					**{
						k: row[k]
						for k in (
							"payment_entry",
							"payment_date",
							"sales_invoice",
							"property",
							"property_unit",
							"amount",
						)
					},
					"tenant": tenants[row.customer],
					"fee_percent": fee_percent,
					"management_fee": flt(flt(row.amount) * fee_percent / 100, 2),
				},
			)
		for row in self.get_expenses(properties):
			self.append(
				"expenses",
				{
					"maintenance_request": row.name,
					"property_unit": row.property_unit,
					"description": row.subject,
					"expense_date": row.expense_date,
					"amount": row.total_cost,
				},
			)
		self.calculate_totals()

	def calculate_totals(self):
		self.total_collected = flt(sum(flt(r.amount) for r in self.income), 2)
		self.management_fee = flt(sum(flt(r.management_fee) for r in self.income), 2)
		self.total_expenses = flt(sum(flt(r.amount) for r in self.expenses), 2)
		self.net_payout = flt(self.total_collected - self.management_fee - self.total_expenses, 2)

	# ------------------------------------------------------------ lifecycle
	def before_submit(self):
		if not self.income and not self.expenses:
			frappe.throw(_("Nothing to settle for this period."))
		self.validate_not_settled()

	def validate_not_settled(self):
		"""Re-check at submit time in case another statement settled the same items meanwhile."""
		properties = self.get_properties()
		available = (
			{(r.payment_entry, r.sales_invoice) for r in self.get_collections(properties)}
			if properties
			else set()
		)
		for row in self.income:
			if (row.payment_entry, row.sales_invoice) not in available:
				frappe.throw(
					_(
						"Row {0}: payment {1} is already settled or no longer valid. Click Get Details again."
					).format(row.idx, row.payment_entry)
				)
		for row in self.expenses:
			settled = frappe.db.get_value("Maintenance Request", row.maintenance_request, "owner_statement")
			if settled and settled != self.name:
				frappe.throw(
					_("Row {0}: {1} is already settled in {2}.").format(
						row.idx, row.maintenance_request, settled
					)
				)

	def on_submit(self):
		for row in self.expenses:
			frappe.db.set_value("Maintenance Request", row.maintenance_request, "owner_statement", self.name)
		if flt(self.net_payout) > 0:
			self.db_set("journal_entry", self.make_payout_entry().name)
		elif flt(self.net_payout) < 0:
			frappe.msgprint(
				_(
					"Expenses exceed collections; {0} is due from the owner. No payout entry was created."
				).format(frappe.format_value(abs(self.net_payout), {"fieldtype": "Currency"})),
				indicator="orange",
			)

	def make_payout_entry(self):
		from erpnext.accounts.party import get_party_account

		expense_account = require_setting("owner_payout_account")
		validate_account(expense_account, self.company, _("Owner Payout Account"))
		supplier = self.supplier or ensure_supplier(self.property_owner)
		payable = get_party_account("Supplier", supplier, self.company)
		remark = _("Owner payout {0} for {1} ({2} to {3})").format(
			self.name, self.owner_name, self.from_date, self.to_date
		)
		return make_journal_entry(
			self.company,
			self.posting_date,
			[
				{"account": expense_account, "debit": self.net_payout},
				{"account": payable, "credit": self.net_payout, "party_type": "Supplier", "party": supplier},
			],
			remark,
		)

	def on_cancel(self):
		cancel_document("Journal Entry", self.journal_entry)
		frappe.db.set_value("Maintenance Request", {"owner_statement": self.name}, "owner_statement", None)

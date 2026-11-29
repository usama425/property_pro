# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from property_pro.utils.erpnext import validate_account

DEFAULT_ITEMS = {
	# settings field: (item code, item name)
	"rent_item": ("PP-RENT", "Rent"),
	"late_fee_item": ("PP-LATE-FEE", "Late Payment Fee"),
	"maintenance_item": ("PP-MAINTENANCE", "Maintenance Recharge"),
}

# settings field: (account name, root type, preferred parent group names)
DEFAULT_ACCOUNTS = {
	"security_deposit_account": (
		"Tenant Security Deposits",
		"Liability",
		["Current Liabilities", "Duties and Taxes"],
	),
	"deposit_deduction_account": (
		"Security Deposit Deductions",
		"Income",
		["Indirect Income", "Direct Income"],
	),
	"owner_payout_account": ("Owner Payouts", "Expense", ["Indirect Expenses", "Direct Expenses"]),
}


class PropertySettings(Document):
	def validate(self):
		if cint(self.invoice_days_before) < 0:
			frappe.throw(_("Raise Invoice (Days Before Due Date) cannot be negative."))
		if self.company:
			validate_account(self.security_deposit_account, self.company, _("Security Deposit Account"))
			validate_account(self.deposit_deduction_account, self.company, _("Deduction Account"))
			validate_account(self.owner_payout_account, self.company, _("Owner Payout Account"))
		for field in ("rent_item", "late_fee_item", "maintenance_item"):
			item = self.get(field)
			if item and frappe.db.get_value("Item", item, "is_stock_item"):
				frappe.throw(_("{0} must be a non-stock (service) item.").format(frappe.bold(item)))

	@frappe.whitelist()
	def setup_defaults(self):
		if not self.company:
			frappe.throw(_("Select a Company first."))
		self.save()
		created = create_defaults(self.company)
		return created


def _item_group() -> str | None:
	for name in ("Services", "All Item Groups"):
		if frappe.db.exists("Item Group", name):
			return name
	return frappe.db.get_value(
		"Item Group", [["is_group", "=", 1], ["parent_item_group", "is", "not set"]], "name"
	)


def _uom() -> str | None:
	for name in ("Nos", "Unit"):
		if frappe.db.exists("UOM", name):
			return name
	return frappe.db.get_value("UOM", {}, "name")


def _parent_account(company: str, root_type: str, preferred: list[str]) -> str | None:
	abbr = frappe.get_cached_value("Company", company, "abbr")
	for name in preferred:
		account = f"{name} - {abbr}"
		if frappe.db.exists("Account", {"name": account, "is_group": 1}):
			return account
	# Any non-root group of the right type
	return frappe.db.get_value(
		"Account",
		[
			["company", "=", company],
			["root_type", "=", root_type],
			["is_group", "=", 1],
			["parent_account", "is", "set"],
		],
		"name",
		order_by="lft",
	)


def create_defaults(company: str) -> list[str]:
	"""Create the service items and ledger accounts PropertyPro needs, and point the settings at them.

	Existing settings values are never overwritten, so this is safe to run more than once.
	"""
	settings = frappe.get_single("Property Settings")
	created = []

	group, uom = _item_group(), _uom()
	for field, (code, name) in DEFAULT_ITEMS.items():
		if settings.get(field):
			continue
		# Look up by item_code too: with "naming series" item naming the record name differs from the code.
		item = frappe.db.exists("Item", code) or frappe.db.get_value("Item", {"item_code": code}, "name")
		if not item:
			if not (group and uom):
				continue
			item = (
				frappe.get_doc(
					{
						"doctype": "Item",
						"item_code": code,
						"item_name": name,
						"item_group": group,
						"stock_uom": uom,
						"is_stock_item": 0,
						"include_item_in_manufacturing": 0,
						"description": _("{0} (PropertyPro)").format(name),
					}
				)
				.insert(ignore_permissions=True)
				.name
			)
			created.append(_("Item {0}").format(item))
		settings.set(field, item)

	for field, (account_name, root_type, preferred) in DEFAULT_ACCOUNTS.items():
		if settings.get(field):
			continue
		abbr = frappe.get_cached_value("Company", company, "abbr")
		account = f"{account_name} - {abbr}"
		if not frappe.db.exists("Account", account):
			parent = _parent_account(company, root_type, preferred)
			if not parent:
				continue
			frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": account_name,
					"company": company,
					"parent_account": parent,
					"is_group": 0,
				}
			).insert(ignore_permissions=True)
			created.append(_("Account {0}").format(account))
		settings.set(field, account)

	settings.company = settings.company or company
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
	return created

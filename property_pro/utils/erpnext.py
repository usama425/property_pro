"""ERPNext integration: customers, suppliers, Sales Invoices and Journal Entries.

Everything that touches ERPNext accounting lives here, so the DocType controllers stay small.
"""

import frappe
from frappe import _
from frappe.utils import flt, formatdate, getdate, nowdate

from property_pro.utils.schedule import split_charges
from property_pro.utils.settings import get_company, get_settings, require_setting


# ---------------------------------------------------------------- masters
def _default_or_root(
	doctype: str, parent_field: str, settings_doctype: str, settings_field: str
) -> str | None:
	"""Selling/Buying Settings default, else the root of the tree (if the setup wizard created one)."""
	value = frappe.db.get_single_value(settings_doctype, settings_field)
	if value:
		return value
	return frappe.db.get_value(
		doctype, [["is_group", "=", 1], [parent_field, "is", "not set"]], "name"
	) or frappe.db.get_value(doctype, {"is_group": 0}, "name")


def ensure_customer(tenant) -> str:
	"""Return the tenant's Customer, creating it on first use."""
	if isinstance(tenant, str):
		tenant = frappe.get_doc("Tenant", tenant)
	if tenant.customer and frappe.db.exists("Customer", tenant.customer):
		return tenant.customer

	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": tenant.tenant_name,
			"customer_type": "Company" if tenant.tenant_type == "Company" else "Individual",
			"customer_group": _default_or_root(
				"Customer Group", "parent_customer_group", "Selling Settings", "customer_group"
			),
			"territory": _default_or_root("Territory", "parent_territory", "Selling Settings", "territory"),
		}
	)
	customer.flags.ignore_permissions = True
	customer.insert()
	frappe.db.set_value("Tenant", tenant.name, "customer", customer.name)
	tenant.customer = customer.name
	return customer.name


def ensure_supplier(owner) -> str:
	"""Return the property owner's Supplier, creating it on first use."""
	if isinstance(owner, str):
		owner = frappe.get_doc("Property Owner", owner)
	if owner.supplier and frappe.db.exists("Supplier", owner.supplier):
		return owner.supplier

	supplier = frappe.get_doc(
		{
			"doctype": "Supplier",
			"supplier_name": owner.owner_name,
			"supplier_type": "Company" if owner.owner_type == "Company" else "Individual",
			"supplier_group": _default_or_root(
				"Supplier Group", "parent_supplier_group", "Buying Settings", "supplier_group"
			),
		}
	)
	supplier.flags.ignore_permissions = True
	supplier.insert()
	frappe.db.set_value("Property Owner", owner.name, "supplier", supplier.name)
	owner.supplier = supplier.name
	return supplier.name


def try_create_party(fn, doc, label: str):
	"""Create a Customer/Supplier without blocking the save if ERPNext isn't set up yet.

	The party is created again, with a proper error, when it is actually needed for accounting.
	"""
	frappe.db.savepoint("pp_party")
	try:
		fn(doc)
	except Exception:
		frappe.db.rollback(save_point="pp_party")
		if hasattr(frappe, "clear_last_message"):
			frappe.clear_last_message()
		frappe.log_error(title=f"PropertyPro: could not create {label} for {doc.name}")


def get_cost_center(company: str) -> str | None:
	return get_settings().cost_center or frappe.get_cached_value("Company", company, "cost_center")


# ---------------------------------------------------------------- sales invoices
def _new_invoice(company: str, customer: str, due_date, lease=None):
	si = frappe.new_doc("Sales Invoice")
	si.company = company
	si.customer = customer
	si.posting_date = nowdate()
	si.due_date = max(getdate(due_date or nowdate()), getdate(nowdate()))
	if lease:
		si.lease_contract = lease.name
		si.property = lease.property
		si.property_unit = lease.property_unit
	return si


def _apply_taxes(si):
	template = get_settings().taxes_and_charges
	if not template:
		return
	from erpnext.controllers.accounts_controller import get_taxes_and_charges

	si.taxes_and_charges = template
	si.set("taxes", [])
	for tax in get_taxes_and_charges("Sales Taxes and Charges Template", template) or []:
		si.append("taxes", tax)


def _finish_invoice(si, submit: bool):
	si.set_missing_values()
	_apply_taxes(si)
	si.flags.ignore_permissions = True
	si.insert()
	if submit:
		si.submit()
	return si


def _period_label(row) -> str:
	return f"{formatdate(row.period_start)} - {formatdate(row.period_end)}"


def create_rent_invoice(lease, row, submit: bool | None = None):
	"""Raise the Sales Invoice for one rent schedule row and link it back to the row."""
	settings = get_settings()
	rent_item = require_setting("rent_item", settings)
	company = get_company(lease)
	customer = ensure_customer(lease.tenant)
	submit = settings.auto_submit_invoices if submit is None else submit
	cost_center = get_cost_center(company)

	si = _new_invoice(company, customer, row.due_date, lease)
	si.rent_period_start = row.period_start
	si.rent_period_end = row.period_end
	period = _period_label(row)
	si.append(
		"items",
		{
			"item_code": rent_item,
			"qty": 1,
			"rate": flt(row.rent_amount),
			"description": _("Rent for {0} ({1})").format(lease.property_unit, period),
			"cost_center": cost_center,
		},
	)
	charges = [c.as_dict() for c in lease.charges]
	for charge, amount in zip(charges, split_charges(row.charges_amount, charges), strict=False):
		if amount:
			si.append(
				"items",
				{
					"item_code": charge.item or rent_item,
					"qty": 1,
					"rate": amount,
					"description": _("{0} for {1} ({2})").format(
						charge.charge_type, lease.property_unit, period
					),
					"cost_center": cost_center,
				},
			)

	_finish_invoice(si, bool(submit))
	frappe.db.set_value(
		"Lease Rent Schedule",
		row.name,
		{"sales_invoice": si.name, "status": "Unpaid", "outstanding_amount": si.grand_total},
		update_modified=False,
	)
	row.sales_invoice, row.status, row.outstanding_amount = si.name, "Unpaid", si.grand_total
	return si


def create_late_fee_invoice(lease, row, amount: float):
	settings = get_settings()
	item = require_setting("late_fee_item", settings)
	company = get_company(lease)
	si = _new_invoice(company, ensure_customer(lease.tenant), nowdate(), lease)
	si.is_late_fee = 1
	si.rent_period_start = row.period_start
	si.rent_period_end = row.period_end
	si.append(
		"items",
		{
			"item_code": item,
			"qty": 1,
			"rate": flt(amount),
			"description": _("Late payment fee on {0} for {1}").format(row.sales_invoice, _period_label(row)),
			"cost_center": get_cost_center(company),
		},
	)
	_finish_invoice(si, bool(settings.auto_submit_invoices))
	frappe.db.set_value("Lease Rent Schedule", row.name, "late_fee_invoice", si.name, update_modified=False)
	return si


def create_maintenance_invoice(request):
	"""Recharge maintenance costs to the tenant."""
	item = require_setting("maintenance_item")
	lease = frappe.get_doc("Lease Contract", request.lease_contract) if request.lease_contract else None
	company = get_company(lease)
	si = _new_invoice(company, ensure_customer(request.tenant), nowdate(), lease)
	si.property = request.property
	si.property_unit = request.property_unit
	si.maintenance_request = request.name
	for line in request.cost_items:
		si.append(
			"items",
			{
				"item_code": item,
				"qty": flt(line.qty) or 1,
				"rate": flt(line.rate),
				"description": f"{request.subject}: {line.description}",
				"cost_center": get_cost_center(company),
			},
		)
	return _finish_invoice(si, submit=False)


# ---------------------------------------------------------------- journal entries
def _party_fields(account: str, party_type: str | None, party: str | None) -> dict:
	"""Receivable/Payable accounts need a party on every Journal Entry row."""
	if frappe.get_cached_value("Account", account, "account_type") in ("Receivable", "Payable"):
		if not party:
			frappe.throw(_("Account {0} needs a party. Choose a plain liability account.").format(account))
		return {"party_type": party_type, "party": party}
	return {}


def make_journal_entry(
	company: str, posting_date, lines: list[dict], remark: str, reference_no=None, reference_date=None
):
	"""Create and submit a Journal Entry.

	Each line: {"account", "debit" | "credit", optional "party_type", "party"}.
	"""
	cost_center = get_cost_center(company)
	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = company
	je.posting_date = posting_date
	je.user_remark = remark
	if reference_no:
		je.cheque_no = reference_no
		je.cheque_date = reference_date or posting_date
	for line in lines:
		if not flt(line.get("debit")) and not flt(line.get("credit")):
			continue
		je.append(
			"accounts",
			{
				"account": line["account"],
				"debit_in_account_currency": flt(line.get("debit")),
				"credit_in_account_currency": flt(line.get("credit")),
				"cost_center": cost_center,
				**_party_fields(line["account"], line.get("party_type"), line.get("party")),
			},
		)
	je.flags.ignore_permissions = True
	je.insert()
	je.submit()
	return je


def cancel_document(doctype: str, name: str | None):
	"""Cancel a submitted ERPNext document if it is still submitted."""
	if name and frappe.db.get_value(doctype, name, "docstatus") == 1:
		doc = frappe.get_doc(doctype, name)
		doc.flags.ignore_permissions = True
		doc.cancel()


def get_mode_of_payment_account(mode_of_payment: str, company: str) -> str:
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_bank_cash_account

	return get_bank_cash_account(mode_of_payment, company).get("account")


def validate_account(account: str | None, company: str, label: str):
	if not account:
		return
	acc_company = frappe.get_cached_value("Account", account, "company")
	if acc_company != company:
		frappe.throw(
			_("{0} {1} belongs to company {2}, not {3}.").format(label, account, acc_company, company)
		)

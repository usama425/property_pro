# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import validate_email_address

from property_pro.utils.erpnext import ensure_customer, try_create_party
from property_pro.utils.portal import invite_portal_user


class Tenant(Document):
	def validate(self):
		self.tenant_name = (self.tenant_name or "").strip()
		if self.email:
			validate_email_address(self.email, throw=True)
		self.warn_duplicate()
		if self.status == "Blacklisted" and self.has_active_lease():
			frappe.msgprint(_("This tenant still has an active lease."), indicator="orange", alert=True)

	def warn_duplicate(self):
		if not self.id_number:
			return
		other = frappe.db.get_value(
			"Tenant",
			{"id_number": self.id_number, "name": ("!=", self.name)},
			["name", "tenant_name"],
			as_dict=True,
		)
		if other:
			frappe.msgprint(
				_("Tenant {0} ({1}) has the same ID number.").format(other.tenant_name, other.name),
				indicator="orange",
				alert=True,
			)

	def has_active_lease(self) -> bool:
		return bool(
			frappe.db.exists("Lease Contract", {"tenant": self.name, "docstatus": 1, "status": "Active"})
		)

	def after_insert(self):
		try_create_party(ensure_customer, self, "Customer")

	def on_update(self):
		before = self.get_doc_before_save()
		if before and self.customer and before.tenant_name != self.tenant_name:
			frappe.db.set_value("Customer", self.customer, "customer_name", self.tenant_name)

	@frappe.whitelist()
	def invite_to_portal(self):
		"""Portal login to view the lease, invoices and raise maintenance requests."""
		return invite_portal_user(self, "Tenant", self.tenant_name)

	@frappe.whitelist()
	def create_customer(self):
		return ensure_customer(self)

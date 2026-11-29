# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, validate_email_address

from property_pro.utils.erpnext import ensure_supplier, try_create_party
from property_pro.utils.portal import invite_portal_user


class PropertyOwner(Document):
	def validate(self):
		if self.email:
			validate_email_address(self.email, throw=True)
		if not 0 <= flt(self.management_fee_percent) <= 100:
			frappe.throw(_("Management Fee % must be between 0 and 100."))

	def after_insert(self):
		try_create_party(ensure_supplier, self, "Supplier")

	def on_update(self):
		before = self.get_doc_before_save()
		if before and self.supplier and before.owner_name != self.owner_name:
			frappe.db.set_value("Supplier", self.supplier, "supplier_name", self.owner_name)

	@frappe.whitelist()
	def invite_to_portal(self):
		"""Give the owner a portal login to see properties and download statements."""
		return invite_portal_user(self, "Property Owner", self.owner_name)

	@frappe.whitelist()
	def create_supplier(self):
		return ensure_supplier(self)

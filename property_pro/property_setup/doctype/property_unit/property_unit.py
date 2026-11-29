# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document

from property_pro.utils.occupancy import update_property_occupancy

MANUAL_STATUSES = ("Vacant", "Reserved", "Under Maintenance")


def make_unit_name(property_name: str, unit_number: str) -> str:
	abbr = frappe.db.get_value("Property", property_name, "abbr") or property_name
	number = re.sub(r"\s+", "", unit_number or "").upper()
	return f"{abbr}-{number}"


class PropertyUnit(Document):
	def autoname(self):
		self.unit_number = (self.unit_number or "").strip()
		self.name = make_unit_name(self.property, self.unit_number)
		if frappe.db.exists("Property Unit", self.name):
			frappe.throw(
				_("Unit {0} already exists in this property.").format(frappe.bold(self.unit_number)),
				frappe.DuplicateEntryError,
			)

	def validate(self):
		self.validate_status()
		if not self.is_new() and self.has_value_changed("property") and self.has_leases():
			frappe.throw(_("A unit with leases cannot be moved to another property."))

	def validate_status(self):
		before = None if self.is_new() else self.get_doc_before_save()
		if not before or before.status == self.status:
			return
		if (
			self.current_lease
			and before.status in ("Occupied", "Reserved")
			and self.status in MANUAL_STATUSES
		):
			frappe.throw(
				_("This unit is held by lease {0}. Terminate or cancel the lease to free it.").format(
					frappe.bold(self.current_lease)
				)
			)
		if self.status == "Occupied" and not self.current_lease:
			frappe.throw(_("A unit becomes Occupied automatically when a lease starts."))

	def has_leases(self) -> bool:
		return bool(frappe.db.exists("Lease Contract", {"property_unit": self.name, "docstatus": ("<", 2)}))

	def on_update(self):
		update_property_occupancy(self.property)

	def after_delete(self):
		update_property_occupancy(self.property)

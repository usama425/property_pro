# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from property_pro.utils.occupancy import update_property_occupancy

MAX_BULK_UNITS = 500


class Property(Document):
	def validate(self):
		self.abbr = re.sub(r"[^A-Za-z0-9]", "", self.abbr or "").upper()
		if not self.abbr:
			frappe.throw(_("Abbreviation must contain letters or numbers."))
		if not 0 <= flt(self.management_fee_percent) <= 100:
			frappe.throw(_("Management Fee % must be between 0 and 100."))
		self.validate_abbr()

	def validate_abbr(self):
		clash = frappe.db.get_value(
			"Property", {"abbr": self.abbr, "name": ("!=", self.name)}, "property_name"
		)
		if clash:
			frappe.throw(_("Abbreviation {0} is already used by {1}.").format(frappe.bold(self.abbr), clash))
		if (
			not self.is_new()
			and self.has_value_changed("abbr")
			and frappe.db.exists("Property Unit", {"property": self.name})
		):
			frappe.throw(
				_("The abbreviation is part of every unit name, so it cannot change once units exist.")
			)

	def on_update(self):
		update_property_occupancy(self.name)

	@frappe.whitelist()
	def bulk_create_units(
		self,
		prefix: str = "",
		start: int = 1,
		end: int = 10,
		floor: int | None = None,
		unit_type: str | None = None,
		market_rent: float = 0,
		bedrooms: int | None = None,
		area_sqft: float | None = None,
	) -> dict:
		"""Create a numbered run of units, e.g. prefix "A" and 101-110 gives A101 ... A110."""
		start, end = cint(start), cint(end)
		if end < start:
			frappe.throw(_("'To' must be greater than or equal to 'From'."))
		if end - start + 1 > MAX_BULK_UNITS:
			frappe.throw(_("Create at most {0} units at a time.").format(MAX_BULK_UNITS))

		created, skipped = [], []
		for number in range(start, end + 1):
			unit_number = f"{prefix or ''}{number}"
			if frappe.db.exists("Property Unit", {"property": self.name, "unit_number": unit_number}):
				skipped.append(unit_number)
				continue
			unit = frappe.get_doc(
				{
					"doctype": "Property Unit",
					"property": self.name,
					"unit_number": unit_number,
					"unit_type": unit_type,
					"floor": cint(floor) if floor not in (None, "") else None,
					"market_rent": flt(market_rent),
					"bedrooms": cint(bedrooms) if bedrooms not in (None, "") else None,
					"area_sqft": flt(area_sqft) if area_sqft not in (None, "") else None,
				}
			)
			unit.insert()
			created.append(unit.name)
		update_property_occupancy(self.name)
		return {"created": created, "skipped": skipped}

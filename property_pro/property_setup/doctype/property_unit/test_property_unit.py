# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from property_pro.tests.factories import make_property, make_unit


class TestPropertyUnit(FrappeTestCase):
	def test_name_uses_property_abbreviation(self):
		unit = make_unit("a 102")
		self.assertEqual(unit, "TT-A102")

	def test_duplicate_unit_number_rejected(self):
		make_unit("103")
		dup = frappe.get_doc({"doctype": "Property Unit", "property": make_property(), "unit_number": "103"})
		self.assertRaises(frappe.DuplicateEntryError, dup.insert)

	def test_occupied_cannot_be_set_manually(self):
		unit = frappe.get_doc("Property Unit", make_unit("104"))
		unit.status = "Occupied"
		self.assertRaises(frappe.ValidationError, unit.save)

	def test_property_occupancy_counts(self):
		prop = make_property()
		make_unit("105")
		total = frappe.db.count("Property Unit", {"property": prop})
		self.assertEqual(frappe.db.get_value("Property", prop, "total_units"), total)

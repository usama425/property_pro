# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from property_pro.tests.factories import make_owner, make_property


class TestProperty(FrappeTestCase):
	def test_abbreviation_is_normalised_and_unique(self):
		prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "_Test Sea View",
				"abbr": "s-v 1",
				"property_owner": make_owner(),
			}
		).insert()
		self.assertEqual(prop.abbr, "SV1")
		clash = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "_Test Other",
				"abbr": "SV1",
				"property_owner": make_owner(),
			}
		)
		self.assertRaises(frappe.ValidationError, clash.insert)

	def test_bulk_create_units(self):
		prop = frappe.get_doc("Property", make_property())
		result = prop.bulk_create_units(prefix="B", start=1, end=3, floor=1, market_rent=25000)
		self.assertEqual(len(result["created"]) + len(result["skipped"]), 3)
		self.assertTrue(frappe.db.exists("Property Unit", f"{prop.abbr}-B1"))
		again = prop.bulk_create_units(prefix="B", start=1, end=3)
		self.assertEqual(len(again["created"]), 0)

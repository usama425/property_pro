# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import time_diff_in_hours

from property_pro.tests.factories import make_unit


class TestMaintenanceRequest(FrappeTestCase):
	def make_request(self, **kw):
		return frappe.get_doc(
			{
				"doctype": "Maintenance Request",
				"subject": "_Test leaking tap",
				"description": "Kitchen tap leaking",
				"property_unit": make_unit("301"),
				**kw,
			}
		).insert()

	def test_sla_due_by_follows_priority(self):
		frappe.db.set_single_value("Property Settings", "sla_urgent_hours", 4)
		request = self.make_request(priority="Urgent")
		self.assertAlmostEqual(time_diff_in_hours(request.due_by, request.reported_on), 4, places=2)

	def test_costs_and_resolution(self):
		request = self.make_request(cost_items=[{"description": "Washer", "qty": 2, "rate": 150}])
		self.assertEqual(request.total_cost, 300)
		request.set_status("Resolved", "Replaced washer")
		self.assertEqual(request.status, "Resolved")
		self.assertTrue(request.resolved_on)
		self.assertGreaterEqual(request.resolution_hours, 0)
		request.set_status("Open")
		self.assertIsNone(request.resolved_on)

	def test_assignment_moves_to_assigned(self):
		request = self.make_request(assigned_to="Administrator")
		self.assertEqual(request.status, "Assigned")

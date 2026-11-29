# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from property_pro.tests.factories import make_lease, make_tenant, make_unit


class TestLeaseContract(FrappeTestCase):
	def test_draft_builds_schedule_and_totals(self):
		lease = make_lease(
			make_unit("201"),
			make_tenant(),
			billing_frequency="Quarterly",
			charges=[{"charge_type": "Parking", "amount": 2000}],
		)
		self.assertEqual(lease.status, "Draft")
		self.assertEqual(lease.lease_months, 12)
		self.assertEqual(len(lease.rent_schedule), 4)
		self.assertEqual(lease.rent_schedule[0].total_amount, 126000)  # (40000 + 2000) x 3
		self.assertEqual(lease.total_contract_value, 504000)
		self.assertTrue(all(r.status == "Not Billed" for r in lease.rent_schedule))

	def test_schedule_regenerates_on_change(self):
		lease = make_lease(make_unit("202"), make_tenant())
		lease.billing_frequency = "Half-Yearly"
		lease.save()
		self.assertEqual(len(lease.rent_schedule), 2)

	def test_end_before_start_rejected(self):
		self.assertRaises(
			frappe.ValidationError,
			make_lease,
			make_unit("203"),
			make_tenant(),
			start="2026-06-01",
			end="2026-05-01",
		)

	def test_blacklisted_tenant_rejected(self):
		tenant = make_tenant("_Test Blacklisted", "03009998877")
		frappe.db.set_value("Tenant", tenant, "status", "Blacklisted")
		self.assertRaises(frappe.ValidationError, make_lease, make_unit("204"), tenant)

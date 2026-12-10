# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

try:
	from frappe.tests import UnitTestCase
except ImportError:  # Frappe 14 and 15
	from frappe.tests.utils import FrappeTestCase as UnitTestCase
from frappe.utils import getdate

from property_pro.leasing.report.tenant_aging.tenant_aging import bucket_for
from property_pro.utils.schedule import (
	build_rent_schedule,
	calculate_late_fee,
	escalated_rent,
	lease_duration_months,
	prorate_row,
	schedule_status,
	split_charges,
)


class TestRentSchedule(UnitTestCase):
	def test_monthly_full_year(self):
		rows = build_rent_schedule("2026-01-01", "2026-12-31", 50000)
		self.assertEqual(len(rows), 12)
		self.assertTrue(all(r["rent_amount"] == 50000 for r in rows))
		self.assertEqual(rows[0]["due_date"], getdate("2026-01-01"))
		self.assertEqual(rows[-1]["period_end"], getdate("2026-12-31"))

	def test_periods_anchor_to_start_date(self):
		# Starting on the 31st must not drift to the 28th after February.
		rows = build_rent_schedule("2026-01-31", "2026-05-30", 1000)
		self.assertEqual(
			[str(r["period_start"]) for r in rows], ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"]
		)

	def test_quarterly_with_charges(self):
		rows = build_rent_schedule("2026-01-01", "2026-12-31", 30000, "Quarterly", monthly_charges=5000)
		self.assertEqual(len(rows), 4)
		self.assertEqual(rows[0]["rent_amount"], 90000)
		self.assertEqual(rows[0]["charges_amount"], 15000)
		self.assertEqual(rows[0]["total_amount"], 105000)

	def test_short_last_period_is_prorated(self):
		rows = build_rent_schedule("2026-01-01", "2026-02-14", 28000)
		self.assertEqual(len(rows), 2)
		self.assertEqual(rows[1]["period_end"], getdate("2026-02-14"))
		self.assertEqual(rows[1]["rent_amount"], 14000)  # 14 of 28 days in February

	def test_annual_escalation_compounds(self):
		rows = build_rent_schedule("2026-01-01", "2028-12-31", 10000, "Yearly", escalation_percent=10)
		self.assertEqual([r["rent_amount"] for r in rows], [120000, 132000, 145200])
		self.assertAlmostEqual(escalated_rent(10000, 10, "2026-01-01", "2028-06-01"), 12100)

	def test_invalid_input(self):
		self.assertRaises(ValueError, build_rent_schedule, "2026-02-01", "2026-01-01", 1000)
		self.assertRaises(ValueError, build_rent_schedule, "2026-01-01", "2026-12-31", 1000, "Weekly")

	def test_duration_months(self):
		self.assertEqual(lease_duration_months("2026-01-01", "2026-12-31"), 12)
		self.assertEqual(lease_duration_months("2026-03-15", "2027-03-14"), 12)
		self.assertEqual(lease_duration_months("2026-01-01", "2026-06-30"), 6)

	def test_prorate_on_termination(self):
		row = build_rent_schedule("2026-04-01", "2026-04-30", 30000)[0]
		short = prorate_row(row, "2026-04-10")
		self.assertEqual(short["period_end"], getdate("2026-04-10"))
		self.assertEqual(short["rent_amount"], 10000)
		self.assertEqual(prorate_row(row, "2026-05-15")["rent_amount"], 30000)  # later end: unchanged

	def test_late_fee(self):
		self.assertEqual(calculate_late_fee(50000, "Percentage", 2), 1000)
		self.assertEqual(calculate_late_fee(50000, "Fixed", 750), 750)
		self.assertEqual(calculate_late_fee(0, "Fixed", 750), 0)
		self.assertEqual(calculate_late_fee(50000, "Percentage", 0), 0)

	def test_split_charges_adds_up(self):
		charges = [{"amount": 1000}, {"amount": 2000}, {"amount": 333}]
		parts = split_charges(10000, charges)
		self.assertEqual(len(parts), 3)
		self.assertAlmostEqual(sum(parts), 10000, places=2)
		self.assertEqual(split_charges(100, []), [])

	def test_schedule_status(self):
		today = "2026-06-15"
		self.assertEqual(schedule_status(0, 100, 100, "2026-06-01", today), "Unpaid")
		self.assertEqual(schedule_status(1, 100, 0, "2026-06-01", today), "Paid")
		self.assertEqual(schedule_status(1, 100, 100, "2026-06-01", today), "Overdue")
		self.assertEqual(schedule_status(1, 100, 40, "2026-06-30", today), "Partly Paid")
		self.assertEqual(schedule_status(1, 100, 100, "2026-06-30", today), "Unpaid")

	def test_aging_buckets(self):
		self.assertEqual(bucket_for(-3), "not_due")
		self.assertEqual(bucket_for(0), "not_due")
		self.assertEqual(bucket_for(30), "b0_30")
		self.assertEqual(bucket_for(45), "b31_60")
		self.assertEqual(bucket_for(90), "b61_90")
		self.assertEqual(bucket_for(91), "b90")

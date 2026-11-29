"""Pure rent-schedule maths. No database access, so it is easy to unit test."""

from dateutil.relativedelta import relativedelta
from frappe.utils import add_days, add_months, date_diff, flt, getdate

FREQUENCY_MONTHS = {"Monthly": 1, "Quarterly": 3, "Half-Yearly": 6, "Yearly": 12}


def lease_duration_months(start_date, end_date) -> int:
	"""Whole months covered by a lease, counting the end date as inclusive (Jan 1 - Dec 31 = 12)."""
	diff = relativedelta(add_days(getdate(end_date), 1), getdate(start_date))
	return diff.years * 12 + diff.months


def escalated_rent(monthly_rent, escalation_percent, lease_start, on_date) -> float:
	"""Monthly rent after compounding the annual escalation for every completed lease year."""
	years = relativedelta(getdate(on_date), getdate(lease_start)).years
	return flt(monthly_rent) * (1 + flt(escalation_percent) / 100) ** max(years, 0)


def build_rent_schedule(
	start_date,
	end_date,
	monthly_rent,
	frequency="Monthly",
	escalation_percent=0,
	monthly_charges=0,
	precision=2,
) -> list[dict]:
	"""Split a lease into billing periods.

	* Periods are anchored to the lease start date, so billing never drifts (Jan 31 -> Feb 28 -> Mar 31).
	* Rent escalates on each lease anniversary, based on the period start date.
	* A short final period is prorated by days.
	* Rent is billed in advance: the due date is the first day of the period.
	"""
	start, end = getdate(start_date), getdate(end_date)
	if end < start:
		raise ValueError("End date cannot be before start date")
	months = FREQUENCY_MONTHS.get(frequency)
	if not months:
		raise ValueError(f"Unknown billing frequency: {frequency}")

	rows, index, period_start = [], 0, start
	while period_start <= end:
		full_period_end = add_days(add_months(start, months * (index + 1)), -1)
		period_end = min(getdate(full_period_end), end)
		factor = (date_diff(period_end, period_start) + 1) / (date_diff(full_period_end, period_start) + 1)

		rate = escalated_rent(monthly_rent, escalation_percent, start, period_start)
		rent = flt(rate * months * factor, precision)
		charges = flt(flt(monthly_charges) * months * factor, precision)
		rows.append(
			{
				"period_start": period_start,
				"period_end": period_end,
				"due_date": period_start,
				"rent_amount": rent,
				"charges_amount": charges,
				"total_amount": flt(rent + charges, precision),
			}
		)
		index += 1
		period_start = getdate(add_days(full_period_end, 1))
	return rows


def prorate_row(row: dict, new_period_end, precision=2) -> dict:
	"""Shorten a billing period (e.g. on termination) and scale its amounts by days."""
	start, old_end, new_end = (
		getdate(row["period_start"]),
		getdate(row["period_end"]),
		getdate(new_period_end),
	)
	if new_end >= old_end:
		return dict(row)
	factor = (date_diff(new_end, start) + 1) / (date_diff(old_end, start) + 1)
	rent = flt(flt(row["rent_amount"]) * factor, precision)
	charges = flt(flt(row["charges_amount"]) * factor, precision)
	return {
		**row,
		"period_end": new_end,
		"rent_amount": rent,
		"charges_amount": charges,
		"total_amount": flt(rent + charges, precision),
	}


def calculate_late_fee(outstanding, fee_type, fee_value, precision=2) -> float:
	"""Fixed amount, or a percentage of the overdue amount."""
	if flt(outstanding) <= 0 or flt(fee_value) <= 0:
		return 0.0
	if fee_type == "Percentage":
		return flt(flt(outstanding) * flt(fee_value) / 100, precision)
	return flt(fee_value, precision)


def split_charges(total_charges, charges: list[dict], precision=2) -> list[float]:
	"""Split a period's charge total across lease charge lines in proportion to their monthly amounts.

	The last line takes the rounding remainder so the parts always add up exactly.
	"""
	monthly_total = sum(flt(c.get("amount")) for c in charges)
	if not charges or monthly_total <= 0:
		return []
	parts, allocated = [], 0.0
	for i, c in enumerate(charges):
		if i == len(charges) - 1:
			part = flt(flt(total_charges) - allocated, precision)
		else:
			part = flt(flt(total_charges) * flt(c.get("amount")) / monthly_total, precision)
			allocated += part
		parts.append(part)
	return parts


def schedule_status(docstatus, grand_total, outstanding, due_date, today) -> str:
	"""Rent row status derived from its Sales Invoice."""
	if docstatus == 0:
		return "Unpaid"
	if flt(outstanding) <= 0:
		return "Paid"
	if getdate(due_date) < getdate(today):
		return "Overdue"
	if flt(outstanding) < flt(grand_total):
		return "Partly Paid"
	return "Unpaid"

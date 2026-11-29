# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = get_data(filters)
	return get_columns(), data, None, get_chart(data), get_summary(data)


def get_columns():
	return [
		{
			"fieldname": "property",
			"label": _("Property"),
			"fieldtype": "Link",
			"options": "Property",
			"width": 200,
		},
		{"fieldname": "total_units", "label": _("Units"), "fieldtype": "Int", "width": 80},
		{"fieldname": "occupied", "label": _("Occupied"), "fieldtype": "Int", "width": 90},
		{"fieldname": "reserved", "label": _("Reserved"), "fieldtype": "Int", "width": 90},
		{"fieldname": "vacant", "label": _("Vacant"), "fieldtype": "Int", "width": 80},
		{"fieldname": "maintenance", "label": _("Maintenance"), "fieldtype": "Int", "width": 105},
		{"fieldname": "occupancy", "label": _("Occupancy %"), "fieldtype": "Percent", "width": 110},
		{
			"fieldname": "potential_rent",
			"label": _("Potential Rent / Month"),
			"fieldtype": "Currency",
			"width": 160,
		},
		{
			"fieldname": "contracted_rent",
			"label": _("Contracted Rent / Month"),
			"fieldtype": "Currency",
			"width": 170,
		},
		{
			"fieldname": "vacancy_loss",
			"label": _("Vacancy Loss / Month"),
			"fieldtype": "Currency",
			"width": 160,
		},
	]


def get_data(filters):
	conditions, values = ["1=1"], {"today": nowdate()}
	if filters.property:
		conditions.append("pu.property = %(property)s")
		values["property"] = filters.property
	if filters.property_type:
		conditions.append("p.property_type = %(property_type)s")
		values["property_type"] = filters.property_type
	if filters.unit_type:
		conditions.append("pu.unit_type = %(unit_type)s")
		values["unit_type"] = filters.unit_type

	rows = frappe.db.sql(
		f"""
		select
			pu.property, p.property_name,
			count(*) as total_units,
			sum(pu.status = 'Occupied') as occupied,
			sum(pu.status = 'Reserved') as reserved,
			sum(pu.status = 'Vacant') as vacant,
			sum(pu.status = 'Under Maintenance') as maintenance,
			sum(coalesce(pu.market_rent, 0)) as potential_rent,
			sum(case when pu.status != 'Occupied' then coalesce(pu.market_rent, 0) else 0 end) as vacancy_loss,
			sum(coalesce(lc.monthly_rent, 0)) as contracted_rent
		from `tabProperty Unit` pu
		join `tabProperty` p on p.name = pu.property
		left join `tabLease Contract` lc on lc.name = pu.current_lease and pu.status = 'Occupied'
		where {" and ".join(conditions)}
		group by pu.property, p.property_name
		order by p.property_name
		""",
		values,
		as_dict=True,
	)
	for row in rows:
		row.occupancy = flt(flt(row.occupied) * 100 / row.total_units, 1) if row.total_units else 0
	return rows


def get_chart(data):
	if not data:
		return None
	return {
		"data": {
			"labels": [d.property_name or d.property for d in data],
			"datasets": [
				{"name": _("Occupied"), "values": [d.occupied for d in data]},
				{"name": _("Reserved"), "values": [d.reserved for d in data]},
				{"name": _("Vacant"), "values": [d.vacant for d in data]},
				{"name": _("Under Maintenance"), "values": [d.maintenance for d in data]},
			],
		},
		"type": "bar",
		"barOptions": {"stacked": 1},
		"colors": ["#2f9e44", "#339af0", "#adb5bd", "#fd7e14"],
	}


def get_summary(data):
	total = sum(d.total_units for d in data)
	occupied = sum(flt(d.occupied) for d in data)
	return [
		{"label": _("Total Units"), "value": total, "datatype": "Int"},
		{
			"label": _("Occupancy"),
			"value": flt(occupied * 100 / total, 1) if total else 0,
			"datatype": "Percent",
			"indicator": "green" if total and occupied / total >= 0.9 else "orange",
		},
		{
			"label": _("Contracted Rent / Month"),
			"value": sum(flt(d.contracted_rent) for d in data),
			"datatype": "Currency",
		},
		{
			"label": _("Vacancy Loss / Month"),
			"value": sum(flt(d.vacancy_loss) for d in data),
			"datatype": "Currency",
			"indicator": "red",
		},
	]

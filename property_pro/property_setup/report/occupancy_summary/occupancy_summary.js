// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Occupancy Summary"] = {
	filters: [
		{ fieldname: "property", label: __("Property"), fieldtype: "Link", options: "Property" },
		{ fieldname: "property_type", label: __("Property Type"), fieldtype: "Select", options: ["", "Residential", "Commercial", "Mixed Use"] },
		{ fieldname: "unit_type", label: __("Unit Type"), fieldtype: "Link", options: "Unit Type" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "occupancy" && data) {
			const color = data.occupancy >= 90 ? "green" : data.occupancy >= 70 ? "orange" : "red";
			value = `<span style="color: var(--${color}-600); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};

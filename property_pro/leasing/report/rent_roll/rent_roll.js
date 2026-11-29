// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Rent Roll"] = {
	filters: [
		{ fieldname: "as_on_date", label: __("As On"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "property", label: __("Property"), fieldtype: "Link", options: "Property" },
		{ fieldname: "tenant", label: __("Tenant"), fieldtype: "Link", options: "Tenant" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "days_left" && data.days_left <= 60) {
			value = `<span style="color: var(--orange-600); font-weight: 600">${value}</span>`;
		}
		if (column.fieldname === "outstanding" && data.outstanding > 0) {
			value = `<span style="color: var(--red-600)">${value}</span>`;
		}
		return value;
	},
};

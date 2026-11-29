// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Lease Expiry"] = {
	filters: [
		{ fieldname: "days", label: __("Ending Within (Days)"), fieldtype: "Int", default: 90, reqd: 1 },
		{ fieldname: "property", label: __("Property"), fieldtype: "Link", options: "Property" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "renewal_status") {
			const color = data.renewal_docstatus === 1 ? "green" : data.renewal ? "orange" : "red";
			value = `<span class="indicator-pill ${color}">${value}</span>`;
		}
		if (column.fieldname === "days_left" && data.days_left <= 30) {
			value = `<span style="color: var(--red-600); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};

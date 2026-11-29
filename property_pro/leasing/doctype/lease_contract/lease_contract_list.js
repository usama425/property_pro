// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.listview_settings["Lease Contract"] = {
	add_fields: ["status", "end_date", "total_outstanding"],
	get_indicator(doc) {
		if (doc.status === "Active" && doc.end_date && frappe.datetime.get_day_diff(doc.end_date, frappe.datetime.get_today()) <= 60) {
			return [__("Ending Soon"), "orange", "status,=,Active"];
		}
		return property_pro.indicator(doc.status);
	},
	formatters: {
		total_outstanding(value) {
			return value > 0 ? `<span class="text-danger">${property_pro.format_currency(value)}</span>` : property_pro.format_currency(value);
		},
	},
};

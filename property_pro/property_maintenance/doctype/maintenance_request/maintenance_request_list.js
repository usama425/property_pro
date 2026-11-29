// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.listview_settings["Maintenance Request"] = {
	add_fields: ["status", "priority", "is_overdue"],
	get_indicator(doc) {
		if (doc.is_overdue && !["Resolved", "Closed", "Cancelled"].includes(doc.status)) {
			return [__("SLA Breached"), "red", "is_overdue,=,1"];
		}
		return property_pro.indicator(doc.status);
	},
};

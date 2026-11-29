// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.listview_settings["Property Unit"] = {
	add_fields: ["status", "tenant_name"],
	get_indicator: (doc) => property_pro.indicator(doc.status),
};

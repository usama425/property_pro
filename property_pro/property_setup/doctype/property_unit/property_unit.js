// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property Unit", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Vacant" || frm.doc.status === "Reserved") {
			frm.add_custom_button(__("New Lease"), () =>
				frappe.new_doc("Lease Contract", { property_unit: frm.doc.name, monthly_rent: frm.doc.market_rent }), __("Create"));
		}
		frm.add_custom_button(__("Maintenance Request"), () =>
			frappe.new_doc("Maintenance Request", { property_unit: frm.doc.name }), __("Create"));
		if (frm.doc.current_lease) {
			frm.add_custom_button(__("Current Lease"), () => frappe.set_route("Form", "Lease Contract", frm.doc.current_lease), __("View"));
		}
		const locked = ["Occupied"].includes(frm.doc.status) || (frm.doc.status === "Reserved" && frm.doc.current_lease);
		frm.set_df_property("status", "read_only", locked ? 1 : 0);
	},
});

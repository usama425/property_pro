// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property Owner", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Property"), () => frappe.new_doc("Property", { property_owner: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Owner Statement"), () => frappe.new_doc("Owner Statement", { property_owner: frm.doc.name }), __("Create"));
		if (!frm.doc.user && frm.doc.email) {
			frm.add_custom_button(__("Invite to Portal"), () =>
				frm.call("invite_to_portal").then(() => {
					frappe.show_alert({ message: __("Portal access granted"), indicator: "green" });
					frm.reload_doc();
				}));
		}
		if (!frm.doc.supplier) {
			frm.add_custom_button(__("Create Supplier"), () => frm.call("create_supplier").then(() => frm.reload_doc()));
		} else {
			frm.add_custom_button(__("Supplier Ledger"), () =>
				frappe.set_route("query-report", "General Ledger", { party_type: "Supplier", party: [frm.doc.supplier] }), __("View"));
		}
	},
});

// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Tenant", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("New Lease"), () => frappe.new_doc("Lease Contract", { tenant: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Maintenance Request"), () => frappe.new_doc("Maintenance Request", { tenant: frm.doc.name }), __("Create"));
		if (!frm.doc.user && frm.doc.email) {
			frm.add_custom_button(__("Invite to Portal"), () =>
				frm.call("invite_to_portal").then(() => {
					frappe.show_alert({ message: __("Portal access granted"), indicator: "green" });
					frm.reload_doc();
				}));
		}
		if (!frm.doc.customer) {
			frm.add_custom_button(__("Create Customer"), () => frm.call("create_customer").then(() => frm.reload_doc()));
		} else {
			frm.add_custom_button(__("Customer Ledger"), () =>
				frappe.set_route("query-report", "General Ledger", { party_type: "Customer", party: [frm.doc.customer] }), __("View"));
			frm.add_custom_button(__("Invoices"), () =>
				frappe.set_route("List", "Sales Invoice", { customer: frm.doc.customer }), __("View"));
		}
		if (frm.doc.status === "Blacklisted") {
			frm.dashboard.set_headline_alert(__("This tenant is blacklisted and cannot sign new leases."), "red");
		}
	},
});

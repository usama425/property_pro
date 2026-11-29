// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Lease Termination", {
	setup(frm) {
		frm.set_query("lease_contract", () => ({ filters: { docstatus: 1, status: ["in", ["Active", "Expired"]] } }));
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.doc.termination_date) {
			frm.set_value("termination_date", frappe.datetime.get_today());
		}
		if (frm.doc.security_deposit_refund) {
			frm.add_custom_button(__("Deposit Refund"), () =>
				frappe.set_route("Form", "Security Deposit", frm.doc.security_deposit_refund));
		}
	},
});

// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Security Deposit", {
	setup(frm) {
		frm.set_query("lease_contract", () => ({ filters: { docstatus: 1 } }));
	},
	refresh(frm) {
		frm.trigger("show_balance");
	},
	lease_contract(frm) {
		frm.trigger("show_balance");
	},
	transaction_type(frm) {
		frm.trigger("show_balance");
	},
	show_balance(frm) {
		if (!frm.doc.lease_contract) return;
		frappe.call("property_pro.leasing.doctype.lease_contract.lease_contract.get_deposit_summary", {
			lease: frm.doc.lease_contract,
		}).then(({ message: s }) => {
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline(__("Deposit required {0} · held {1}", [
				property_pro.format_currency(s.required), property_pro.format_currency(s.held),
			]));
			if (frm.doc.docstatus === 0 && !frm.doc.amount) {
				const amount = frm.doc.transaction_type === "Refund" ? s.held : Math.max(s.required - s.held, 0);
				if (amount) frm.set_value("amount", amount);
			}
		});
	},
	amount: (frm) => frm.trigger("calculate"),
	calculate(frm) {
		const deductions = (frm.doc.deductions || []).reduce((sum, d) => sum + flt(d.amount), 0);
		frm.set_value("total_deductions", deductions);
		frm.set_value("net_refund", frm.doc.transaction_type === "Refund" ? flt(frm.doc.amount) - deductions : 0);
	},
});

frappe.ui.form.on("Security Deposit Deduction", {
	amount: (frm) => frm.trigger("calculate"),
	deductions_remove: (frm) => frm.trigger("calculate"),
});

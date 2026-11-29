// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property Settings", {
	setup(frm) {
		const by_company = (extra) => () => ({
			filters: { company: frm.doc.company, is_group: 0, ...extra },
		});
		frm.set_query("security_deposit_account", by_company({ root_type: "Liability" }));
		frm.set_query("deposit_deduction_account", by_company({ root_type: "Income" }));
		frm.set_query("owner_payout_account", by_company({ root_type: "Expense" }));
		frm.set_query("cost_center", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
		frm.set_query("taxes_and_charges", () => ({ filters: { company: frm.doc.company } }));
		["rent_item", "late_fee_item", "maintenance_item"].forEach((f) =>
			frm.set_query(f, () => ({ filters: { is_stock_item: 0, disabled: 0 } }))
		);
	},

	refresh(frm) {
		frm.add_custom_button(__("Create Default Items & Accounts"), () => {
			frm.call("setup_defaults").then(({ message }) => {
				frm.reload_doc();
				frappe.msgprint(
					message && message.length
						? __("Created: {0}", [message.join(", ")])
						: __("Everything was already set up.")
				);
			});
		});
	},
});

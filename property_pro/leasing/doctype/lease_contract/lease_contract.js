// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Lease Contract", {
	setup(frm) {
		// All units are offered: a unit can be leased ahead for dates after its current lease.
		// The server rejects overlapping periods.
		frm.set_query("property_unit", () => ({ filters: { status: ["!=", "Under Maintenance"] } }));
		frm.set_query("tenant", () => ({ filters: { status: ["!=", "Blacklisted"] } }));
		frm.set_query("item", "charges", () => ({ filters: { is_stock_item: 0, disabled: 0 } }));
	},

	refresh(frm) {
		// the schedule is generated from the lease terms
		frm.set_df_property("rent_schedule", "cannot_add_rows", true);
		frm.set_df_property("rent_schedule", "cannot_delete_rows", true);
		frm.set_indicator_formatter("sales_invoice", (row) => property_pro.STATUS_COLORS[row.status] || "gray");
		if (frm.doc.docstatus === 1) {
			frm.trigger("add_dashboard");
			frm.trigger("add_actions");
		}
		if (frm.doc.docstatus === 0 && frm.doc.property_unit && !frm.doc.monthly_rent) {
			frm.trigger("property_unit");
		}
	},

	add_dashboard(frm) {
		const fmt = property_pro.format_currency;
		const outstanding = frm.doc.total_outstanding || 0;
		frm.dashboard.add_indicator(__("Invoiced: {0}", [fmt(frm.doc.total_invoiced)]), "blue");
		frm.dashboard.add_indicator(__("Outstanding: {0}", [fmt(outstanding)]), outstanding > 0 ? "red" : "green");
		if (frm.doc.security_deposit_amount) {
			const held = frm.doc.deposit_received || 0;
			frm.dashboard.add_indicator(
				__("Deposit: {0} of {1}", [fmt(held), fmt(frm.doc.security_deposit_amount)]),
				held >= frm.doc.security_deposit_amount ? "green" : "orange"
			);
		}
		const days_left = frappe.datetime.get_day_diff(frm.doc.end_date, frappe.datetime.get_today());
		if (frm.doc.status === "Active" && days_left >= 0 && days_left <= 60) {
			frm.dashboard.set_headline_alert(
				__("This lease ends in {0} days. Consider a renewal.", [days_left]),
				"yellow"
			);
		}
	},

	add_actions(frm) {
		const active = ["Active", "Renewed", "Terminated", "Expired"].includes(frm.doc.status);
		if (active) {
			frm.add_custom_button(__("Raise Due Invoices"), () =>
				frm.call("create_due_invoices").then(({ message }) => {
					frappe.show_alert({
						message: message && message.length
							? __("Raised {0} invoice(s)", [message.length])
							: __("Nothing is due yet"),
						indicator: message && message.length ? "green" : "blue",
					});
					frm.reload_doc();
				}), __("Billing"));
			frm.add_custom_button(__("Refresh Payment Status"), () =>
				frm.call("refresh_billing_status").then(() => frm.reload_doc()), __("Billing"));
			frm.add_custom_button(__("Rent Invoices"), () =>
				frappe.set_route("List", "Sales Invoice", { lease_contract: frm.doc.name }), __("Billing"));
		}
		if (["Active", "Expired"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Renew Lease"), () => frm.trigger("renew"), __("Actions"));
		}
		if (frm.doc.status === "Active") {
			frm.add_custom_button(__("Terminate Lease"), () =>
				frappe.new_doc("Lease Termination", { lease_contract: frm.doc.name }), __("Actions"));
		}
		if (active) {
			frm.add_custom_button(__("Record Deposit"), () =>
				frappe.new_doc("Security Deposit", { lease_contract: frm.doc.name, transaction_type: "Receipt",
					amount: Math.max((frm.doc.security_deposit_amount || 0) - (frm.doc.deposit_received || 0), 0) }),
				__("Actions"));
			frm.add_custom_button(__("Maintenance Request"), () =>
				frappe.new_doc("Maintenance Request", { property_unit: frm.doc.property_unit, tenant: frm.doc.tenant,
					lease_contract: frm.doc.name }), __("Actions"));
		}
	},

	renew(frm) {
		frappe.prompt(
			[{ fieldname: "months", fieldtype: "Int", label: __("Renewal Term (Months)"), default: frm.doc.lease_months || 12, reqd: 1 }],
			({ months }) => frm.call("make_renewal", { months }).then(({ message }) => frappe.set_route("Form", "Lease Contract", message)),
			__("Renew Lease"),
			__("Create Renewal")
		);
	},

	property_unit(frm) {
		if (!frm.doc.property_unit || frm.doc.monthly_rent) return;
		frappe.db.get_value("Property Unit", frm.doc.property_unit, "market_rent").then(({ message }) => {
			if (message && message.market_rent) frm.set_value("monthly_rent", message.market_rent);
		});
	},

	start_date(frm) {
		if (frm.doc.start_date && !frm.doc.end_date) {
			frm.set_value("end_date", frappe.datetime.add_days(frappe.datetime.add_months(frm.doc.start_date, 12), -1));
		}
	},
});

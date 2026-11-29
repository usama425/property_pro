// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Maintenance Request", {
	refresh(frm) {
		if (frm.is_new()) return;
		const status = frm.doc.status;
		const set = (s, notes) => frm.call("set_status", { status: s, notes }).then(() => frm.reload_doc());

		if (["Open", "Assigned", "On Hold"].includes(status)) {
			frm.add_custom_button(__("Start Work"), () => set("In Progress"), __("Status"));
		}
		if (status === "In Progress") {
			frm.add_custom_button(__("Put On Hold"), () => set("On Hold"), __("Status"));
		}
		if (["Open", "Assigned", "In Progress", "On Hold"].includes(status)) {
			frm.add_custom_button(__("Resolve"), () =>
				frappe.prompt(
					{ fieldname: "notes", fieldtype: "Small Text", label: __("Resolution Notes"), reqd: 1, default: frm.doc.resolution_notes },
					({ notes }) => set("Resolved", notes), __("Resolve Request"), __("Resolve")
				), __("Status"));
			frm.add_custom_button(__("Cancel Request"), () =>
				frappe.confirm(__("Cancel this maintenance request?"), () => set("Cancelled")), __("Status"));
		}
		if (status === "Resolved") {
			frm.add_custom_button(__("Close"), () => set("Closed"), __("Status"));
		}
		if (["Resolved", "Closed", "Cancelled"].includes(status)) {
			frm.add_custom_button(__("Reopen"), () => set("Open"), __("Status"));
		}
		if (frm.doc.cost_borne_by === "Tenant" && ["Resolved", "Closed"].includes(status) && !frm.doc.tenant_invoice && frm.doc.total_cost > 0) {
			frm.add_custom_button(__("Invoice Tenant"), () =>
				frm.call("create_tenant_invoice").then(({ message }) => frappe.set_route("Form", "Sales Invoice", message)), __("Create"));
		}
		if (frm.doc.is_overdue && !["Resolved", "Closed", "Cancelled"].includes(status)) {
			frm.dashboard.set_headline_alert(__("SLA breached: this request was due {0}.", [frappe.datetime.comment_when(frm.doc.due_by)]), "red");
		} else if (frm.doc.due_by && !["Resolved", "Closed", "Cancelled"].includes(status)) {
			frm.dashboard.set_headline(__("Resolve by {0}", [frappe.datetime.str_to_user(frm.doc.due_by)]));
		}
	},
	cost_items_remove: (frm) => frm.trigger("calculate_total"),
	calculate_total(frm) {
		frm.set_value("total_cost", (frm.doc.cost_items || []).reduce((s, r) => s + flt(r.amount), 0));
	},
});

function update_cost_row(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", flt(row.qty || 1) * flt(row.rate)).then(() => frm.trigger("calculate_total"));
}

frappe.ui.form.on("Maintenance Cost Item", {
	qty: update_cost_row,
	rate: update_cost_row,
});

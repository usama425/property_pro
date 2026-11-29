// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Owner Statement", {
	setup(frm) {
		frm.set_query("property", () => ({ filters: { property_owner: frm.doc.property_owner } }));
	},
	onload(frm) {
		if (frm.is_new() && !frm.doc.from_date) {
			const last_month = moment(frappe.datetime.get_today()).subtract(1, "month");
			frm.set_value("from_date", last_month.clone().startOf("month").format("YYYY-MM-DD"));
			frm.set_value("to_date", last_month.clone().endOf("month").format("YYYY-MM-DD"));
		}
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.property_owner && frm.doc.from_date && frm.doc.to_date) {
			frm.add_custom_button(__("Get Details"), () =>
				frm.call({ doc: frm.doc, method: "fetch_details", freeze: true }).then(() => {
					frm.refresh_fields();
					frm.dirty();
				})).addClass("btn-primary");
		}
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Download PDF"), () =>
				window.open(`/api/method/property_pro.api.download_document?doctype=Owner%20Statement&name=${encodeURIComponent(frm.doc.name)}`));
		}
	},
});

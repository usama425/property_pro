// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Property", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Add Units"), () => frm.trigger("bulk_units"));
		frm.add_custom_button(__("Occupancy Board"), () => {
			frappe.route_options = { property: frm.doc.name };
			frappe.set_route("occupancy-board");
		}, __("View"));
		frm.add_custom_button(__("Units"), () => frappe.set_route("List", "Property Unit", { property: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Owner Statement"), () =>
			frappe.new_doc("Owner Statement", { property_owner: frm.doc.property_owner, property: frm.doc.name }), __("Create"));
		if (frm.doc.total_units) {
			frm.dashboard.add_indicator(__("Occupancy {0}%", [flt(frm.doc.occupancy_rate, 1)]),
				frm.doc.occupancy_rate >= 90 ? "green" : frm.doc.occupancy_rate >= 70 ? "orange" : "red");
			frm.dashboard.add_indicator(__("{0} of {1} units occupied", [frm.doc.occupied_units, frm.doc.total_units]), "blue");
		}
	},

	property_name(frm) {
		if (frm.doc.property_name && !frm.doc.abbr) {
			const words = frm.doc.property_name.trim().split(/\s+/);
			const abbr = words.length > 1 ? words.map((w) => w[0]).join("") : words[0].slice(0, 3);
			frm.set_value("abbr", abbr.toUpperCase().replace(/[^A-Z0-9]/g, ""));
		}
	},

	bulk_units(frm) {
		const d = new frappe.ui.Dialog({
			title: __("Add Units to {0}", [frm.doc.property_name]),
			fields: [
				{ fieldname: "prefix", fieldtype: "Data", label: __("Prefix"), description: __("e.g. A gives A101, A102 …") },
				{ fieldname: "floor", fieldtype: "Int", label: __("Floor") },
				{ fieldtype: "Column Break" },
				{ fieldname: "start", fieldtype: "Int", label: __("From Number"), reqd: 1, default: 101 },
				{ fieldname: "end", fieldtype: "Int", label: __("To Number"), reqd: 1, default: 110 },
				{ fieldtype: "Section Break" },
				{ fieldname: "unit_type", fieldtype: "Link", label: __("Unit Type"), options: "Unit Type" },
				{ fieldname: "bedrooms", fieldtype: "Int", label: __("Bedrooms") },
				{ fieldtype: "Column Break" },
				{ fieldname: "market_rent", fieldtype: "Currency", label: __("Market Rent (Monthly)") },
				{ fieldname: "area_sqft", fieldtype: "Float", label: __("Area (sq ft)") },
				{ fieldtype: "Section Break" },
				{ fieldname: "preview", fieldtype: "HTML" },
			],
			primary_action_label: __("Create Units"),
			primary_action(values) {
				frm.call("bulk_create_units", values).then(({ message }) => {
					d.hide();
					frappe.msgprint(
						__("Created {0} unit(s).", [message.created.length]) +
							(message.skipped.length ? "<br>" + __("Skipped existing: {0}", [message.skipped.join(", ")]) : "")
					);
					frm.reload_doc();
				});
			},
		});
		const preview = () => {
			const v = d.get_values(true);
			const count = Math.max((v.end || 0) - (v.start || 0) + 1, 0);
			const sample = count ? `${frm.doc.abbr}-${(v.prefix || "").toUpperCase()}${v.start} … ${frm.doc.abbr}-${(v.prefix || "").toUpperCase()}${v.end}` : "";
			d.fields_dict.preview.$wrapper.html(
				`<p class="text-muted">${__("{0} unit(s) will be created", [count])}${sample ? ": " + frappe.utils.escape_html(sample) : ""}</p>`
			);
		};
		["prefix", "start", "end"].forEach((f) => d.fields_dict[f].$input.on("input change", preview));
		d.show();
		preview();
	},
});

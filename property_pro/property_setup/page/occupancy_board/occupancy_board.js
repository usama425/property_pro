// Occupancy Board: every unit as a colour-coded tile, grouped by property and floor.
frappe.pages["occupancy-board"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Occupancy Board"),
		single_column: true,
	});
	wrapper.occupancy_board = new OccupancyBoard(page);
};

frappe.pages["occupancy-board"].on_page_show = function (wrapper) {
	const board = wrapper.occupancy_board;
	if (!board) return;
	const options = frappe.route_options || {};
	frappe.route_options = null;
	if (options.property) {
		board.property.set_value(options.property); // triggers refresh via the field's change handler
	} else {
		board.refresh();
	}
};

const STATUSES = ["Vacant", "Reserved", "Occupied", "Under Maintenance"];
const slug = (s) => (s || "").toLowerCase().replace(/\s+/g, "-");
const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));

class OccupancyBoard {
	constructor(page) {
		this.page = page;
		this.$body = $('<div class="pp-board"></div>').appendTo(page.main);
		this.property = page.add_field({
			fieldname: "property",
			label: __("Property"),
			fieldtype: "Link",
			options: "Property",
			change: () => this.refresh(),
		});
		this.unit_type = page.add_field({
			fieldname: "unit_type",
			label: __("Unit Type"),
			fieldtype: "Link",
			options: "Unit Type",
			change: () => this.refresh(),
		});
		this.status = page.add_field({
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: ["", ...STATUSES].map((s) => ({ value: s, label: s ? __(s) : __("All Statuses") })),
			change: () => this.render(),
		});
		page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
		page.add_inner_button(__("New Lease"), () => frappe.new_doc("Lease Contract"));
		this.$body.on("click", ".pp-unit", (e) => this.open_unit($(e.currentTarget).data("unit")));
	}

	refresh() {
		frappe
			.call("property_pro.api.get_occupancy_board", {
				property: this.property.get_value() || null,
				unit_type: this.unit_type.get_value() || null,
			})
			.then(({ message }) => {
				this.data = message;
				this.render();
			});
	}

	render() {
		const data = this.data;
		if (!data) return;
		const status_filter = this.status.get_value();
		const summary = `
			<div class="pp-board-summary">
				<div class="pp-board-stat"><span class="label">${__("Occupancy")}</span>
					<span class="value">${data.occupancy}%</span></div>
				${STATUSES.map(
					(s) => `<div class="pp-board-stat"><span class="label"><span class="pp-dot ${slug(s)}"></span>${__(s)}</span>
						<span class="value">${data.counts[s] || 0}</span></div>`
				).join("")}
			</div>`;

		const properties = data.properties
			.map((p) => {
				const units = p.units.filter((u) => !status_filter || u.status === status_filter);
				if (!units.length) return "";
				const floors = {};
				units.forEach((u) => (floors[u.floor ?? ""] = floors[u.floor ?? ""] || []).push(u));
				const rows = Object.keys(floors)
					.sort((a, b) => (a === "" ? 1 : b === "" ? -1 : Number(a) - Number(b)))
					.map(
						(floor) => `
						<div class="pp-board-floor">
							<div class="pp-board-floor-label">${floor === "" ? "—" : __("Floor {0}", [esc(floor)])}</div>
							<div class="pp-board-units">${floors[floor].map((u) => this.tile(u)).join("")}</div>
						</div>`
					)
					.join("");
				return `
					<section class="pp-board-property">
						<div class="pp-board-property-head">
							<h4><a href="/desk/property/${encodeURIComponent(p.name)}">${esc(p.property_name)}</a></h4>
							<span class="text-muted">${__("{0}% occupied · {1} units", [p.occupancy, p.units.length])}</span>
						</div>
						${rows}
					</section>`;
			})
			.join("");

		this.$body.html(
			summary +
				`<div class="pp-board-legend">${STATUSES.map(
					(s) => `<span><span class="pp-dot ${slug(s)}"></span> ${__(s)}</span>`
				).join("")}<span>⚑ ${__("Ends within 60 days")}</span><span>🔧 ${__("Open requests")}</span></div>` +
				(properties || `<div class="pp-board-empty">${__("No units match these filters.")}</div>`)
		);
	}

	tile(u) {
		const sub =
			u.status === "Occupied" || u.status === "Reserved"
				? esc(u.tenant_name || "")
				: u.market_rent
				? property_pro.format_currency(u.market_rent)
				: esc(u.unit_type || "");
		const flags = [
			u.expiring ? `<span class="pp-flag" title="${__("Lease ends {0}", [frappe.datetime.str_to_user(u.lease_end_date)])}">⚑</span>` : "",
			u.open_requests ? `<span class="pp-flag" title="${__("Open maintenance requests")}">🔧 ${u.open_requests}</span>` : "",
			u.outstanding > 0 ? `<span class="pp-flag text-danger" title="${__("Outstanding rent")}">${property_pro.format_currency(u.outstanding)}</span>` : "",
		].join("");
		return `
			<button type="button" class="pp-unit pp-unit-${slug(u.status)}" data-unit="${esc(u.name)}"
				aria-label="${esc(u.unit_number)}: ${__(u.status)}">
				<span class="num">${esc(u.unit_number)}</span>
				<span class="sub">${sub || "&nbsp;"}</span>
				<span class="flags">${flags}</span>
			</button>`;
	}

	open_unit(name) {
		const unit = this.data.properties.flatMap((p) => p.units).find((u) => u.name === name);
		if (!unit) return;
		const d = new frappe.ui.Dialog({
			title: `${unit.property_name} · ${unit.unit_number}`,
			fields: [{ fieldtype: "HTML", fieldname: "info" }],
		});
		const line = (label, value) => (value ? `<tr><td class="text-muted">${label}</td><td>${value}</td></tr>` : "");
		d.fields_dict.info.$wrapper.html(`
			<table class="table table-sm">
				${line(__("Status"), `<span class="indicator-pill ${property_pro.STATUS_COLORS[unit.status]}">${__(unit.status)}</span>`)}
				${line(__("Unit Type"), esc(unit.unit_type))}
				${line(__("Market Rent"), unit.market_rent ? property_pro.format_currency(unit.market_rent) : "")}
				${line(__("Tenant"), esc(unit.tenant_name))}
				${line(__("Current Rent"), unit.monthly_rent ? property_pro.format_currency(unit.monthly_rent) : "")}
				${line(__("Lease Ends"), unit.lease_end_date ? frappe.datetime.str_to_user(unit.lease_end_date) : "")}
				${line(__("Outstanding"), unit.outstanding ? property_pro.format_currency(unit.outstanding) : "")}
				${line(__("Open Requests"), unit.open_requests || "")}
			</table>`);
		d.set_primary_action(__("Open Unit"), () => frappe.set_route("Form", "Property Unit", unit.name));
		if (unit.current_lease) {
			d.add_custom_action(__("Open Lease"), () => frappe.set_route("Form", "Lease Contract", unit.current_lease));
		} else if (unit.status === "Vacant") {
			d.add_custom_action(__("New Lease"), () => {
				d.hide();
				frappe.new_doc("Lease Contract", { property_unit: unit.name });
			});
		}
		d.add_custom_action(__("Report Issue"), () => {
			d.hide();
			frappe.new_doc("Maintenance Request", { property_unit: unit.name });
		});
		d.show();
	}
}

// Shared desk helpers for PropertyPro
frappe.provide("property_pro");

property_pro.STATUS_COLORS = {
	// Units
	Vacant: "gray",
	Reserved: "blue",
	Occupied: "green",
	"Under Maintenance": "orange",
	// Leases
	Draft: "red",
	Active: "green",
	Expired: "gray",
	Terminated: "red",
	Renewed: "purple",
	Cancelled: "red",
	// Rent rows
	"Not Billed": "gray",
	Unpaid: "orange",
	"Partly Paid": "yellow",
	Paid: "green",
	Overdue: "red",
	// Maintenance
	Open: "red",
	Assigned: "blue",
	"In Progress": "orange",
	"On Hold": "yellow",
	Resolved: "green",
	Closed: "gray",
};

property_pro.indicator = (status) => [__(status), property_pro.STATUS_COLORS[status] || "gray", `status,=,${status}`];

property_pro.format_currency = (value) => format_currency(value || 0, frappe.defaults.get_default("currency"));

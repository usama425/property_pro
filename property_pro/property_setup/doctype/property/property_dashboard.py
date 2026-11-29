from frappe import _


def get_data():
	return {
		"fieldname": "property",
		"transactions": [
			{"label": _("Units & Leases"), "items": ["Property Unit", "Lease Contract"]},
			{"label": _("Operations"), "items": ["Maintenance Request"]},
			{"label": _("Accounting"), "items": ["Owner Statement", "Sales Invoice"]},
		],
	}

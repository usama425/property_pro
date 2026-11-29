from frappe import _


def get_data():
	return {
		"fieldname": "property_unit",
		"transactions": [
			{"label": _("Leasing"), "items": ["Lease Contract", "Lease Termination"]},
			{"label": _("Operations"), "items": ["Maintenance Request"]},
			{"label": _("Billing"), "items": ["Sales Invoice"]},
		],
	}

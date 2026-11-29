from frappe import _


def get_data():
	return {
		"fieldname": "tenant",
		"transactions": [
			{"label": _("Leasing"), "items": ["Lease Contract", "Security Deposit", "Lease Termination"]},
			{"label": _("Operations"), "items": ["Maintenance Request"]},
		],
	}

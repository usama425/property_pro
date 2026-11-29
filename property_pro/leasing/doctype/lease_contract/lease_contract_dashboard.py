from frappe import _


def get_data():
	return {
		"fieldname": "lease_contract",
		"non_standard_fieldnames": {"Lease Contract": "renewed_from"},
		"transactions": [
			{"label": _("Billing"), "items": ["Sales Invoice"]},
			{"label": _("Deposits & Exit"), "items": ["Security Deposit", "Lease Termination"]},
			{"label": _("Operations"), "items": ["Maintenance Request", "Lease Contract"]},
		],
	}

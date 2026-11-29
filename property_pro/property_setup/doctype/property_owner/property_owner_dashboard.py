from frappe import _


def get_data():
	return {
		"fieldname": "property_owner",
		"transactions": [
			{"label": _("Portfolio"), "items": ["Property"]},
			{"label": _("Accounting"), "items": ["Owner Statement"]},
		],
	}

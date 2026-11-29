app_name = "property_pro"
app_title = "PropertyPro"
app_publisher = "Usama Abdullah"
app_description = "Real estate and rental management on ERPNext: properties, units, leases, rent invoicing, deposits, maintenance and owner payouts"
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
required_apps = ["frappe", "erpnext"]

# Apps screen / desk
add_to_apps_screen = [
	{
		"name": "property_pro",
		"logo": "/assets/property_pro/images/propertypro-logo.svg",
		"title": "PropertyPro",
		"route": "/desk/propertypro",
		"has_permission": "property_pro.utils.permissions.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/property_pro/css/property_pro.css"
app_include_js = "/assets/property_pro/js/property_pro.js"
web_include_css = "/assets/property_pro/css/property_pro_portal.css"

# Installation. Custom fields on ERPNext doctypes are (re)applied on every migrate so they never go missing.
after_install = "property_pro.install.after_install"
after_migrate = "property_pro.install.after_migrate"
before_uninstall = "property_pro.install.before_uninstall"

# Portal
portal_menu_items = [
	{"title": "My Lease", "route": "/my-lease", "role": "Tenant"},
	{"title": "Maintenance Requests", "route": "/maintenance-requests", "role": "Tenant"},
	{"title": "Owner Statements", "route": "/owner-statements", "role": "Property Owner"},
]

role_home_page = {"Tenant": "my-lease", "Property Owner": "owner-statements"}

# Row-level permissions for portal users and technicians
permission_query_conditions = {
	"Tenant": "property_pro.utils.permissions.tenant_query",
	"Lease Contract": "property_pro.utils.permissions.lease_contract_query",
	"Security Deposit": "property_pro.utils.permissions.security_deposit_query",
	"Maintenance Request": "property_pro.utils.permissions.maintenance_request_query",
	"Property Owner": "property_pro.utils.permissions.property_owner_query",
	"Property": "property_pro.utils.permissions.property_query",
	"Property Unit": "property_pro.utils.permissions.property_unit_query",
	"Owner Statement": "property_pro.utils.permissions.owner_statement_query",
}

has_permission = {
	"Tenant": "property_pro.utils.permissions.has_tenant_permission",
	"Lease Contract": "property_pro.utils.permissions.has_tenant_owned_permission",
	"Security Deposit": "property_pro.utils.permissions.has_tenant_owned_permission",
	"Maintenance Request": "property_pro.utils.permissions.has_maintenance_request_permission",
	"Property Owner": "property_pro.utils.permissions.has_property_owner_permission",
	"Property": "property_pro.utils.permissions.has_property_permission",
	"Property Unit": "property_pro.utils.permissions.has_property_unit_permission",
	"Owner Statement": "property_pro.utils.permissions.has_owner_statement_permission",
}

# Keep lease rent schedules in sync with ERPNext invoices and payments
doc_events = {
	"Sales Invoice": {
		"on_submit": "property_pro.utils.billing.on_sales_invoice_change",
		"on_cancel": "property_pro.utils.billing.on_sales_invoice_cancel",
		"on_trash": "property_pro.utils.billing.on_sales_invoice_trash",
	},
	"Payment Entry": {
		"on_submit": "property_pro.utils.billing.on_payment_entry_change",
		"on_cancel": "property_pro.utils.billing.on_payment_entry_change",
	},
	"Journal Entry": {
		"on_submit": "property_pro.utils.billing.on_journal_entry_change",
		"on_cancel": "property_pro.utils.billing.on_journal_entry_change",
	},
	"User": {
		"on_trash": "property_pro.utils.permissions.unlink_user_on_delete",
	},
}

scheduler_events = {
	"daily": [
		"property_pro.tasks.generate_rent_invoices",
		"property_pro.tasks.sync_rent_schedule_status",
		"property_pro.tasks.apply_late_fees",
		"property_pro.tasks.update_lease_statuses",
		"property_pro.tasks.send_renewal_alerts",
	],
	"hourly": [
		"property_pro.tasks.flag_overdue_maintenance",
	],
}

jinja = {
	"methods": [
		"property_pro.utils.jinja.get_property_settings",
		"property_pro.utils.jinja.get_company_details",
	],
}

before_tests = "property_pro.install.before_tests"

# Cancelling a lease must not cascade into submitted invoices / deposits; those are handled explicitly.
auto_cancel_exempted_doctypes = ["Security Deposit", "Owner Statement"]

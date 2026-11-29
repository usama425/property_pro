# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, flt, get_datetime, now_datetime, time_diff_in_hours

from property_pro.utils.occupancy import get_current_lease
from property_pro.utils.settings import get_settings

OPEN_STATUSES = ("Open", "Assigned", "In Progress", "On Hold")
DONE_STATUSES = ("Resolved", "Closed")
SLA_FIELD = {
	"Urgent": "sla_urgent_hours",
	"High": "sla_high_hours",
	"Medium": "sla_medium_hours",
	"Low": "sla_low_hours",
}


def sla_hours(priority: str) -> int:
	return int(get_settings().get(SLA_FIELD.get(priority, "sla_medium_hours")) or 0)


class MaintenanceRequest(Document):
	def validate(self):
		if self.is_new():
			self.reported_on = self.reported_on or now_datetime()
			self.apply_category_defaults()
		self.link_tenancy()
		self.set_due_by()
		self.calculate_costs()
		self.update_status_fields()

	def apply_category_defaults(self):
		if not self.category:
			return
		priority, assignee = frappe.db.get_value(
			"Maintenance Category", self.category, ["default_priority", "default_assignee"]
		)
		if self.source == "Portal" and priority:
			self.priority = priority  # tenants can't judge urgency; use the category's default
		if assignee and not self.assigned_to:
			self.assigned_to = assignee

	def link_tenancy(self):
		if self.lease_contract and self.tenant:
			return
		lease = get_current_lease(self.property_unit)
		if lease:
			self.lease_contract = self.lease_contract or lease.name
			self.tenant = self.tenant or lease.tenant

	def set_due_by(self):
		before = self.get_doc_before_save()
		if self.due_by and before and before.priority == self.priority:
			return
		hours = sla_hours(self.priority)
		self.due_by = add_to_date(get_datetime(self.reported_on), hours=hours) if hours else None

	def calculate_costs(self):
		for row in self.cost_items:
			row.qty = flt(row.qty) or 1
			row.amount = flt(row.qty * flt(row.rate), row.precision("amount"))
		self.total_cost = flt(sum(r.amount for r in self.cost_items), self.precision("total_cost"))
		if self.tenant_invoice and self.has_value_changed("total_cost"):
			frappe.throw(_("Costs are already invoiced to the tenant ({0}).").format(self.tenant_invoice))
		if self.owner_statement and self.has_value_changed("total_cost"):
			frappe.throw(_("Costs are already settled in owner statement {0}.").format(self.owner_statement))

	def update_status_fields(self):
		if self.status == "Open" and self.assigned_to:
			self.status = "Assigned"
		if self.status in DONE_STATUSES:
			if not self.resolved_on:
				self.resolved_on = now_datetime()
			self.resolution_hours = flt(time_diff_in_hours(self.resolved_on, self.reported_on), 2)
			self.is_overdue = int(
				bool(self.due_by and get_datetime(self.resolved_on) > get_datetime(self.due_by))
			)
		else:
			self.resolved_on = None
			self.resolution_hours = 0
			if self.status == "Cancelled":
				self.is_overdue = 0

	def on_update(self):
		before = self.get_doc_before_save()
		if self.assigned_to and (not before or before.assigned_to != self.assigned_to):
			self.assign_to_user()
		if before and before.status != self.status:
			from property_pro.notifications import notify_maintenance_update

			notify_maintenance_update(self)

	def assign_to_user(self):
		from frappe.desk.form.assign_to import add as add_assignment

		try:
			add_assignment(
				{
					"assign_to": [self.assigned_to],
					"doctype": self.doctype,
					"name": self.name,
					"description": self.subject,
					"priority": "High" if self.priority in ("High", "Urgent") else "Medium",
					"date": get_datetime(self.due_by).date() if self.due_by else None,
				}
			)
		except Exception:
			# Already assigned, or the user has no access; the Assigned To field still records it.
			frappe.clear_messages()

	def on_trash(self):
		if self.owner_statement:
			frappe.throw(_("This request is settled in owner statement {0}.").format(self.owner_statement))

	# ------------------------------------------------------------ actions
	@frappe.whitelist()
	def set_status(self, status: str, notes: str | None = None):
		if status not in OPEN_STATUSES + DONE_STATUSES + ("Cancelled",):
			frappe.throw(_("Invalid status {0}").format(status))
		self.status = status
		if notes:
			self.resolution_notes = notes
		self.save()
		return self.status

	@frappe.whitelist()
	def create_tenant_invoice(self):
		if self.cost_borne_by != "Tenant":
			frappe.throw(_("Set Cost Borne By to Tenant to recharge this work."))
		if self.status not in DONE_STATUSES:
			frappe.throw(_("Resolve the request before invoicing the tenant."))
		if not self.tenant:
			frappe.throw(_("No tenant is linked to this request."))
		if flt(self.total_cost) <= 0:
			frappe.throw(_("Add the cost items first."))
		if self.tenant_invoice:
			return self.tenant_invoice
		frappe.has_permission("Sales Invoice", "create", throw=True)

		from property_pro.utils.erpnext import create_maintenance_invoice

		si = create_maintenance_invoice(self)
		self.db_set("tenant_invoice", si.name)
		return si.name

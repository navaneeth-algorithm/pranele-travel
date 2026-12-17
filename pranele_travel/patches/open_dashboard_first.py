"""Agency members land on their home app after login (now Pranele CRM, see roles.HOME_APP)."""

import frappe

from pranele_travel.roles import set_agency_role


def execute():
	for row in frappe.get_all(
		"Agency User", filters={"parenttype": "Travel Agency"}, fields=["user", "role"]
	):
		set_agency_role(row.user, row.role or "Staff")

"""Give people already listed under an agency their Owner or Staff roles.

Before staff roles existed, agency members had whatever Sales roles an admin gave them.
After this patch everyone listed is Staff (Agency Staff + Sales User, Sales Manager taken
away) unless the agency marks them Owner.
"""

import frappe

from pranele_travel.roles import set_agency_role, setup_roles


def execute():
	setup_roles()
	frappe.db.sql(
		"update `tabAgency User` set role = 'Staff' where parenttype = 'Travel Agency' and ifnull(role, '') = ''"
	)
	for row in frappe.get_all(
		"Agency User", filters={"parenttype": "Travel Agency"}, fields=["user", "role"]
	):
		set_agency_role(row.user, row.role or "Staff")

"""Agency Owner and Agency Staff.

They sit on top of Frappe CRM's own roles, which decide what the CRM screens allow:
- Agency Owner also gets Sales Manager, so they see every enquiry and trip of their agency.
- Agency Staff also gets Sales User, so they see the enquiries and trips they own or are given.
- Both get Flow User, so they can chat with the Pranele Travel agent in Flow (Ctrl+I).
- Both land on Pranele CRM (/crm) after login, unless they chose another app. The travel
  screens are in its Travel menu.

Private fields (ID numbers, bank details) are placed at permission level 1 on their doctype;
grant_private_fields() lets Agency Owner (and System Manager) read and edit that level,
so staff never see them.
"""

import frappe

AGENCY_OWNER = "Agency Owner"
AGENCY_STAFF = "Agency Staff"
PRIVATE_PERMLEVEL = 1
# Frappe's role for chatting in Flow, its AI assistant
FLOW_USER = "Flow User"

ROLES_FOR = {
	"Owner": (AGENCY_OWNER, "Sales Manager", "Sales User", FLOW_USER),
	"Staff": (AGENCY_STAFF, "Sales User", FLOW_USER),
}
# the app people land on after login: Pranele CRM, the one app they see
HOME_APP = "crm"
# Roles this app hands out; taken back when a person leaves or changes role.
MANAGED_ROLES = {AGENCY_OWNER, AGENCY_STAFF, "Sales Manager", FLOW_USER}


def setup_roles():
	for role in (AGENCY_OWNER, AGENCY_STAFF):
		if not frappe.db.exists("Role", role):
			frappe.get_doc(doctype="Role", role_name=role, desk_access=1).insert(ignore_permissions=True)


def set_agency_role(user: str, agency_role: str | None):
	"""Give a person the roles for Owner or Staff; None takes the agency roles away."""
	if user == "Administrator":
		return
	doc = frappe.get_doc("User", user)
	wanted = {role for role in ROLES_FOR.get(agency_role, ()) if frappe.db.exists("Role", role)}
	have = {r.role for r in doc.roles}
	remove = (MANAGED_ROLES & have) - wanted
	if "System Manager" in have:
		remove.discard("Sales Manager")
		remove.discard(FLOW_USER)
	add = wanted - have
	# agency members open Pranele CRM after login
	opens_home = bool(wanted) and not doc.get("default_app")
	if not (add or remove or opens_home):
		return
	if opens_home:
		doc.default_app = HOME_APP
	doc.roles = [r for r in doc.roles if r.role not in remove]
	for role in add:
		doc.append("roles", {"role": role})
	doc.flags.ignore_permissions = True
	doc.save()


def grant_private_fields(doctype: str):
	"""Let Agency Owner read and edit the private (level 1) fields of a doctype."""
	from frappe.permissions import add_permission, update_permission_property

	for role in (AGENCY_OWNER, "System Manager"):
		if not frappe.db.exists(
			"Custom DocPerm", {"parent": doctype, "role": role, "permlevel": PRIVATE_PERMLEVEL}
		):
			add_permission(doctype, role, PRIVATE_PERMLEVEL)
		update_permission_property(doctype, role, PRIVATE_PERMLEVEL, "write", 1, validate=False)

"""An agency owner adds, changes and removes the people who work for their agency.

The people table on Travel Agency stays at permission level 1, read-only for owners, so an
owner cannot hand themselves or anyone else another agency or change rows by hand. These
calls do the changes for them, with the checks:

- an owner manages only their own agency (Pranele admins may name any agency);
- a new person gets a login, with a set-password email, and the Owner or Staff roles;
- a person who already works for another agency, or is a Pranele admin, cannot be added;
- an agency always keeps at least one owner.

The CRM agency page calls these from its People menu (see crm_pages.AGENCY_JS).
"""

import frappe
from frappe import _
from frappe.utils import validate_email_address

from pranele_travel.agency import AGENCY, get_user_agency, sees_all_agencies
from pranele_travel.roles import AGENCY_OWNER, HOME_APP, ROLES_FOR

ROLES = ("Staff", "Owner")


def get_managed_agency(agency: str | None = None) -> str:
	"""The agency the caller may manage: their own if they are its Owner, any for Pranele admins."""
	if sees_all_agencies():
		if not agency or not frappe.db.exists(AGENCY, agency):
			frappe.throw(_("Choose an agency"))
		return agency
	own = get_user_agency()
	if not own or AGENCY_OWNER not in frappe.get_roles():
		frappe.throw(_("Only the agency's owner can change who works for it"), frappe.PermissionError)
	if agency and agency != own:
		frappe.throw(_("You can only change people in your own agency"), frappe.PermissionError)
	if not any(r.user == frappe.session.user and r.role == "Owner" for r in frappe.get_doc(AGENCY, own).users):
		frappe.throw(_("Only the agency's owner can change who works for it"), frappe.PermissionError)
	return own


def check_role(role: str):
	if role not in ROLES:
		frappe.throw(_("Role must be Staff or Owner"))


def save_agency(doc):
	doc.flags.ignore_permissions = True
	doc.save()


@frappe.whitelist(methods=["POST"])
def add_person(email: str, full_name: str, role: str = "Staff", agency: str | None = None) -> dict:
	"""Add someone to the agency. Makes their login if they don't have one yet."""
	agency = get_managed_agency(agency)
	check_role(role)
	email = (email or "").strip().lower()
	if not validate_email_address(email):
		frappe.throw(_("Please enter a valid email address"))
	full_name = (full_name or "").strip()
	if not full_name:
		frappe.throw(_("Please enter the person's name"))

	user = frappe.db.get_value("User", {"name": email}, ["name", "enabled"], as_dict=True)
	if user:
		if "System Manager" in frappe.get_roles(email) or email in ("Administrator", "Guest"):
			frappe.throw(_("{0} can't be added to an agency").format(email))
		other = frappe.db.get_value("Agency User", {"user": email, "parenttype": AGENCY}, "parent")
		if other == agency:
			frappe.throw(_("{0} already works for this agency").format(email))
		if other:
			# don't say which agency: that is another agency's private information
			frappe.throw(_("{0} already works for another agency").format(email))
		if not user.enabled:
			frappe.db.set_value("User", email, "enabled", 1)
		created = False
	else:
		first, _sep, last = full_name.partition(" ")
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": first,
				"last_name": last,
				"send_welcome_email": 1,
				"default_app": HOME_APP,
				"roles": [{"role": r} for r in ROLES_FOR[role] if frappe.db.exists("Role", r)],
			}
		).insert(ignore_permissions=True)
		created = True

	doc = frappe.get_doc(AGENCY, agency)
	doc.append("users", {"user": email, "role": role})
	save_agency(doc)
	return {"user": email, "role": role, "new_login": created}


@frappe.whitelist(methods=["POST"])
def change_role(user: str, role: str, agency: str | None = None) -> dict:
	agency = get_managed_agency(agency)
	check_role(role)
	doc = frappe.get_doc(AGENCY, agency)
	row = find_row(doc, user)
	if row.role == "Owner" and role != "Owner":
		check_keeps_an_owner(doc, user)
	row.role = role
	save_agency(doc)
	return {"user": user, "role": role}


@frappe.whitelist(methods=["POST"])
def remove_person(user: str, agency: str | None = None) -> dict:
	"""Take someone off the agency. They lose its roles and records, and their login is
	turned off, since a login without an agency can see nothing."""
	agency = get_managed_agency(agency)
	doc = frappe.get_doc(AGENCY, agency)
	row = find_row(doc, user)
	if row.role == "Owner":
		check_keeps_an_owner(doc, user)
	doc.users = [r for r in doc.users if r.user != user]
	save_agency(doc)
	if "System Manager" not in frappe.get_roles(user):
		frappe.db.set_value("User", user, "enabled", 0)
	return {"user": user, "removed": True}


def find_row(doc, user):
	for row in doc.users:
		if row.user == user:
			return row
	frappe.throw(_("{0} does not work for this agency").format(user))


def check_keeps_an_owner(doc, user):
	if not any(r.role == "Owner" and r.user != user for r in doc.users):
		frappe.throw(_("The agency needs at least one owner. Make someone else an owner first."))

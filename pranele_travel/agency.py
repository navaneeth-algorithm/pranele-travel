"""Keep each travel agency's records private.

Every record that belongs to an agency carries an ``agency`` link to Travel Agency.
Staff get a User Permission for their own agency (see Travel Agency.sync_user_permissions),
so Frappe shows them only records of that agency. New records are stamped with the
agency of the record they belong to, or else the agency of the person creating them.
"""

import frappe

AGENCY = "Travel Agency"
AGENCY_FIELD = "agency"

# Frappe CRM records that belong to one agency. Later pieces add their own doctypes.
AGENCY_DOCTYPES = (
	"CRM Lead",
	"CRM Deal",
	"Contact",
	"CRM Organization",
	"CRM Task",
	"FCRM Note",
	"CRM Call Log",
)


def get_user_agency(user: str | None = None) -> str | None:
	"""The agency a person works for, or None for Pranele staff and administrators."""
	user = user or frappe.session.user
	if user in ("Administrator", "Guest"):
		return None
	return frappe.db.get_value(
		"User Permission", {"user": user, "allow": AGENCY, "is_default": 1}, "for_value"
	) or frappe.db.get_value("User Permission", {"user": user, "allow": AGENCY}, "for_value")


def set_agency(doc, method=None):
	"""before_insert: fill in the agency when it is empty."""
	if doc.get(AGENCY_FIELD):
		return
	agency = agency_from_parent(doc) or get_user_agency()
	if agency:
		doc.set(AGENCY_FIELD, agency)


def agency_from_parent(doc) -> str | None:
	"""Tasks, notes and calls take the agency of the lead or deal they belong to;
	a deal takes the agency of the lead it came from."""
	parent_doctype = doc.get("reference_doctype")
	parent_name = doc.get("reference_docname")
	if not (parent_doctype and parent_name) and doc.get("lead"):
		parent_doctype, parent_name = "CRM Lead", doc.get("lead")
	if parent_doctype in AGENCY_DOCTYPES and parent_name:
		return frappe.db.get_value(parent_doctype, parent_name, AGENCY_FIELD)
	return None

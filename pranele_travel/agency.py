"""Keep each travel agency's records private.

Every record that belongs to an agency carries an ``agency`` link to Travel Agency.
Staff get a User Permission for their own agency (see Travel Agency.sync_user_permissions),
so Frappe shows them only records of that agency. New records are stamped with the
agency of the record they belong to, or else the agency of the person creating them.
"""

import frappe

AGENCY = "Travel Agency"
AGENCY_FIELD = "agency"

# Frappe CRM records that belong to one agency; they get an `agency` custom field.
CRM_AGENCY_DOCTYPES = (
	"CRM Lead",
	"CRM Deal",
	"Contact",
	"CRM Organization",
	"CRM Task",
	"FCRM Note",
	"CRM Call Log",
)

# This app's own records that belong to one agency; their `agency` field is in the doctype.
APP_AGENCY_DOCTYPES = (
	"Travel Supplier",
	"Rate Contract",
	"Price Request",
	"Supplier Offer",
	"Travel Quote",
	"Trip",
	"Tour Package",
	"Itinerary Version",
	"Booking Request",
	"Traveller Message",
	"Trip Issue",
)

AGENCY_DOCTYPES = CRM_AGENCY_DOCTYPES + APP_AGENCY_DOCTYPES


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


# Link fields that point at the record a new record belongs to, in order of preference.
PARENT_LINKS = (
	("lead", "CRM Lead"),
	("deal", "CRM Deal"),
	("price_request", "Price Request"),
	("supplier", "Travel Supplier"),
	("trip", "Trip"),
)


def agency_from_parent(doc) -> str | None:
	"""A new record takes the agency of the record it belongs to: tasks, notes and calls
	that of their lead or deal; a deal that of its lead; a rate contract that of its
	supplier; a price request that of its deal; an offer that of its price request."""
	parent_doctype = doc.get("reference_doctype")
	parent_name = doc.get("reference_docname")
	if not (parent_doctype and parent_name):
		for fieldname, doctype in PARENT_LINKS:
			if doc.get(fieldname):
				parent_doctype, parent_name = doctype, doc.get(fieldname)
				break
	if parent_doctype in AGENCY_DOCTYPES and parent_name:
		return frappe.db.get_value(parent_doctype, parent_name, AGENCY_FIELD)
	return None


OWNER_FIELDS = {"CRM Lead": "lead_owner", "CRM Deal": "deal_owner"}


def get_agency_users(agency: str) -> set[str]:
	return set(
		frappe.get_all("User Permission", filters={"allow": AGENCY, "for_value": agency}, pluck="user")
	)


def validate_owner_agency(doc, method=None):
	"""validate: a lead or deal can only be given to someone in the same agency."""
	owner = doc.get(OWNER_FIELDS.get(doc.doctype, ""))
	if not owner or not doc.get(AGENCY_FIELD):
		return
	owner_agency = get_user_agency(owner)
	if owner_agency and owner_agency != doc.get(AGENCY_FIELD):
		frappe.throw(
			frappe._("{0} works for agency {1}, not {2}").format(owner, owner_agency, doc.get(AGENCY_FIELD))
		)


@frappe.whitelist()
def get_users(include_all: bool = False):
	"""Frappe CRM's user list (owner and assign-to menus), limited to the person's own agency.

	Replaces crm.api.session.get_users through override_whitelisted_methods."""
	from crm.api.session import get_users as crm_get_users

	users, crm_users = crm_get_users(include_all=include_all)
	if sees_all_agencies():
		return users, crm_users
	agency = get_user_agency()
	if not agency:
		me = frappe.session.user
		return [u for u in users if u.name == me], [u for u in crm_users if u.name == me]

	colleagues = get_agency_users(agency) | {frappe.session.user}
	return (
		[u for u in users if u.name in colleagues],
		[u for u in crm_users if u.name in colleagues],
	)


def sees_all_agencies(user: str | None = None) -> bool:
	"""Pranele admins (System Manager) see every agency. Everyone else must belong to one."""
	user = user or frappe.session.user
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def has_no_agency_access(user: str | None = None) -> bool:
	return not sees_all_agencies(user) and not get_user_agency(user)


def get_permission_query_conditions(user=None, doctype=None):
	"""People who belong to no agency (and are not Pranele admins) see no agency records."""
	return "1=0" if has_no_agency_access(user) else ""


def has_permission(doc, ptype=None, user=None, debug=False):
	return not has_no_agency_access(user)


def record_agency(doctype: str | None, name: str | None) -> str | None:
	if doctype in AGENCY_DOCTYPES and name:
		return frappe.db.get_value(doctype, name, AGENCY_FIELD)
	return None


def check_same_agency(user: str | None, agency: str | None):
	if not (user and agency) or sees_all_agencies(user):
		return
	if get_user_agency(user) != agency:
		frappe.throw(
			frappe._("{0} does not work for this agency, so the record can't be given to them").format(user)
		)


def validate_share(doc, method=None):
	"""DocShare validate: records are shared only with people of the same agency.

	A share opens a record past the User Permission wall (Frappe checks shares after the
	permission hooks), so a share with another agency must never be made."""
	if doc.get("everyone"):
		if record_agency(doc.share_doctype, doc.share_name):
			frappe.throw(frappe._("Agency records can't be shared with everyone"))
		return
	check_same_agency(doc.user, record_agency(doc.share_doctype, doc.share_name))


def validate_assignment(doc, method=None):
	"""ToDo validate: records are assigned only to people of the same agency."""
	check_same_agency(doc.allocated_to, record_agency(doc.reference_type, doc.reference_name))


def dashboard_scope(doctype: str, table):
	"""crm_dashboard_scope hook: the CRM dashboard counts only the user's own agency's records.

	Its queries are raw SQL, so the User Permission wall doesn't apply to them by itself.
	Pranele admins see every agency; a person with no agency sees nothing."""
	if doctype not in AGENCY_DOCTYPES or sees_all_agencies():
		return None
	agency = get_user_agency()
	if not agency:
		return table.name.isnull()
	return table[AGENCY_FIELD] == agency

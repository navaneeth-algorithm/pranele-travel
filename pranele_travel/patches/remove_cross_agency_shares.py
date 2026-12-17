"""Take away shares and assignments that gave a record to someone of another agency (#79)."""

import frappe

from pranele_travel.agency import AGENCY_DOCTYPES, get_user_agency, sees_all_agencies


def execute():
	for doctype, link_type, link_name, person in (
		("DocShare", "share_doctype", "share_name", "user"),
		("ToDo", "reference_type", "reference_name", "allocated_to"),
	):
		rows = frappe.get_all(
			doctype,
			filters={link_type: ("in", AGENCY_DOCTYPES), person: ("is", "set")},
			fields=["name", link_type, link_name, person],
		)
		for row in rows:
			agency = frappe.db.get_value(row[link_type], row[link_name], "agency")
			user = row[person]
			if agency and not sees_all_agencies(user) and get_user_agency(user) != agency:
				frappe.delete_doc(doctype, row.name, force=True, ignore_permissions=True)

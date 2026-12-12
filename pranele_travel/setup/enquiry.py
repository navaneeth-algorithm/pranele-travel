"""Create the trip-detail fields, the enquiry sources, and show the fields on CRM screens."""

import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from pranele_travel.enquiry import TRIP_FIELDS

ENQUIRY_DOCTYPES = ("CRM Lead", "CRM Deal")

# Frappe CRM already has Email, Website and Walk In.
SOURCES = ("WhatsApp", "Phone", "Email", "Website", "Walk In")

SECTION_NAME = "trip_details_section"


def setup_enquiry():
	create_custom_fields({dt: get_trip_fields() for dt in ENQUIRY_DOCTYPES}, update=True)
	for source in SOURCES:
		if not frappe.db.exists("CRM Lead Source", source):
			frappe.get_doc(doctype="CRM Lead Source", source_name=source).insert(ignore_permissions=True)
	for dt in ENQUIRY_DOCTYPES:
		for layout_type in ("Quick Entry", "Side Panel", "Data Fields"):
			add_trip_section(dt, layout_type)


def get_trip_fields():
	# Placed after the status field. Frappe CRM screens use their own layouts (below).
	return [
		{
			"fieldname": "destination",
			"fieldtype": "Data",
			"label": "Destination",
			"in_standard_filter": 1,
			"insert_after": "status",
		},
		{
			"fieldname": "travel_from",
			"fieldtype": "Date",
			"label": "Travel from",
			"insert_after": "destination",
		},
		{
			"fieldname": "travel_to",
			"fieldtype": "Date",
			"label": "Travel to",
			"insert_after": "travel_from",
		},
		{
			"fieldname": "adults",
			"fieldtype": "Int",
			"label": "Adults",
			"default": "1",
			"non_negative": 1,
			"insert_after": "travel_to",
		},
		{
			"fieldname": "children",
			"fieldtype": "Int",
			"label": "Children",
			"default": "0",
			"non_negative": 1,
			"insert_after": "adults",
		},
		{
			"fieldname": "budget",
			"fieldtype": "Currency",
			"label": "Budget",
			"non_negative": 1,
			"insert_after": "children",
		},
	]


def trip_section(layout_type):
	if layout_type == "Side Panel":
		columns = [{"name": "column_trip_all", "fields": list(TRIP_FIELDS)}]
	else:
		columns = [
			{"name": "column_trip_1", "fields": ["destination", "travel_from", "travel_to"]},
			{"name": "column_trip_2", "fields": ["adults", "children", "budget"]},
		]
	return {"label": "Trip details", "name": SECTION_NAME, "opened": True, "columns": columns}


def add_trip_section(doctype, layout_type):
	"""Add a Trip details section to a Frappe CRM screen layout, once."""
	name = f"{doctype}-{layout_type}"
	if not frappe.db.exists("CRM Fields Layout", name):
		return
	doc = frappe.get_doc("CRM Fields Layout", name)
	layout = json.loads(doc.layout or "[]")
	if SECTION_NAME in doc.layout:
		return

	section = trip_section(layout_type)
	if layout and "sections" in layout[0]:
		# Tabbed layout: put the section first in the first tab.
		layout[0]["sections"].insert(0, section)
	elif layout_type == "Side Panel":
		# After the contacts box on deals, at the top on leads.
		position = 1 if layout and layout[0].get("name") == "contacts_section" else 0
		layout.insert(position, section)
	else:
		layout.append(section)

	doc.layout = json.dumps(layout)
	doc.save(ignore_permissions=True)

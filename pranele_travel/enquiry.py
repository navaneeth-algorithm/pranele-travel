"""Trip details on enquiries (CRM Lead) and deals (CRM Deal).

The fields are created by pranele_travel.setup.enquiry. Frappe CRM copies fields with the
same name from a lead to its deal, so the details carry over on conversion.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

TRIP_FIELDS = ("destination", "travel_from", "travel_to", "adults", "children", "budget")


def validate_trip_details(doc, method=None):
	if doc.get("travel_from") and doc.get("travel_to"):
		if getdate(doc.travel_to) < getdate(doc.travel_from):
			frappe.throw(_("Travel end date cannot be before the start date"))

	# The CRM's create dialog sends numbers as text, so cast before comparing.
	if doc.get("adults") not in (None, "") and cint(doc.adults) < 1:
		frappe.throw(_("A trip needs at least 1 adult"))

	if cint(doc.get("children")) < 0:
		frappe.throw(_("Number of children cannot be negative"))

	if flt(doc.get("budget")) < 0:
		frappe.throw(_("Budget cannot be negative"))

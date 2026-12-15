import frappe

from pranele_travel.agency_signup import DOCUMENTS

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.title = frappe._("Join Pranele Travel")
	context.documents = [
		{"field": field, "label": frappe._(label), "needed": needed} for field, label, needed in DOCUMENTS
	]

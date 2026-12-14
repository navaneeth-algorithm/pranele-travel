import frappe

from pranele_travel.itineraries import public_itinerary

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.token = frappe.form_dict.get("token") or ""
	context.trip = public_itinerary(context.token)
	context.title = frappe._("Your itinerary")

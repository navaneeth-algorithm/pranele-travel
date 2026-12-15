import frappe

from pranele_travel.bookings import public_booking

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.token = frappe.form_dict.get("token") or ""
	context.booking = public_booking(context.token)
	context.title = frappe._("Booking request")

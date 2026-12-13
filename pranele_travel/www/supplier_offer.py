import frappe

from pranele_travel.price_requests import public_request_details

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.token = frappe.form_dict.get("token") or ""
	context.request_details = public_request_details(context.token)
	context.title = frappe._("Send your price")

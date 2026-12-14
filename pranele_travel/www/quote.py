import frappe

from pranele_travel.client_quotes import public_quote_details

no_cache = 1


def get_context(context):
	context.no_breadcrumbs = True
	context.token = frappe.form_dict.get("token") or ""
	context.quote = public_quote_details(context.token, frappe.form_dict.get("version"))
	context.title = frappe._("Your trip quote")

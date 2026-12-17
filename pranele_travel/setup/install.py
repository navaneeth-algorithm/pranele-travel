import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from pranele_travel.agency import AGENCY, AGENCY_FIELD, CRM_AGENCY_DOCTYPES
from pranele_travel.clients import setup_clients
from pranele_travel.crm_pages import setup_crm_pages
from pranele_travel.price_requests import setup_price_requests
from pranele_travel.quote_page import setup_quote_page
from pranele_travel.quote_pricing import setup_quote_pricing
from pranele_travel.quotes import setup_quotes
from pranele_travel.roles import setup_roles
from pranele_travel.sending import setup_sending
from pranele_travel.setup.branding import brand_crm_desktop_icon, setup_branding
from pranele_travel.setup.client_forms import setup_company_label, simplify_client_forms
from pranele_travel.setup.enquiry import setup_enquiry
from pranele_travel.setup.one_app import setup_one_app
from pranele_travel.setup.pipeline import setup_pipeline
from pranele_travel.trips import setup_trips


def after_install():
	setup()
	# Existing sites get the deal stages and the plainer client forms from the patches in
	# patches.txt instead.
	setup_pipeline()
	simplify_client_forms()


def after_migrate():
	setup()


def setup():
	create_custom_fields(get_custom_fields(), update=True)
	# Records with no agency are hidden from agency staff instead of shown to every agency.
	frappe.db.set_single_value("System Settings", "apply_strict_user_permissions", 1)
	setup_roles()
	setup_clients()
	setup_price_requests()
	setup_quotes()
	setup_quote_page()
	setup_quote_pricing()
	setup_trips()
	setup_crm_pages()
	setup_sending()
	setup_branding()
	brand_crm_desktop_icon()
	setup_enquiry()
	setup_company_label()
	setup_one_app()
	set_crm_currency()


def set_crm_currency(currency="INR"):
	"""Agencies sell in rupees. With no CRM currency set, the CRM counts in USD: the dashboard
	shows $ and converting an enquiry looks up a live INR to USD rate. Set INR when it is empty,
	and lock it as the CRM does once a currency is chosen."""
	if frappe.db.get_single_value("FCRM Settings", "currency"):
		return
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	frappe.db.set_single_value("FCRM Settings", "currency", currency)
	make_property_setter("FCRM Settings", "currency", "read_only", 1, "Check")


def get_custom_fields():
	agency_field = {
		"fieldname": AGENCY_FIELD,
		"label": "Agency",
		"fieldtype": "Link",
		"options": AGENCY,
		"in_standard_filter": 1,
		"search_index": 1,
		"insert_after": "naming_series",
	}
	fields = {}
	for doctype in CRM_AGENCY_DOCTYPES:
		meta = frappe.get_meta(doctype)
		insert_after = "naming_series" if meta.has_field("naming_series") else meta.fields[0].fieldname
		fields[doctype] = [{**agency_field, "insert_after": insert_after}]
	return fields

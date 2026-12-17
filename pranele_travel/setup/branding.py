"""Show the Pranele name and logo on Frappe CRM screens.

Only fills the CRM brand settings when they are empty, so an admin's own choice is kept.
"""

import frappe

BRAND_NAME = "Pranele"
BRAND_LOGO = "/assets/pranele_travel/logo.svg"
CRM_LOGO = "/assets/crm/images/logo.svg"


def setup_branding():
	settings = frappe.get_single("FCRM Settings")
	changed = False
	for field, value in (("brand_name", BRAND_NAME), ("brand_logo", BRAND_LOGO), ("favicon", BRAND_LOGO)):
		if not settings.get(field):
			settings.set(field, value)
			changed = True
	if changed:
		settings.flags.ignore_mandatory = True
		settings.save(ignore_permissions=True)
	brand_website()


def brand_website():
	"""Frappe's own name shows on the apps screen and the web pages' footer ("Built on Frappe").
	Use the Pranele name there, unless an admin has set their own."""
	values = frappe.db.get_value(
		"Website Settings", None, ["app_name", "app_logo", "footer_powered"], as_dict=True
	)
	if values.app_name in (None, "", "Frappe"):
		frappe.db.set_single_value("Website Settings", "app_name", BRAND_NAME)
	if not values.app_logo:
		frappe.db.set_single_value("Website Settings", "app_logo", BRAND_LOGO)
	if not values.footer_powered:
		frappe.db.set_single_value("Website Settings", "footer_powered", f"{BRAND_NAME} Travel")
	if not frappe.db.get_single_value("Navbar Settings", "app_logo"):
		frappe.db.set_single_value("Navbar Settings", "app_logo", BRAND_LOGO)


def brand_crm_desktop_icon():
	"""The CRM tile on /desk shows the Pranele logo. Its name comes from the translation
	"CRM" -> "Pranele CRM". A logo an admin uploaded themselves is left alone."""
	if not frappe.db.table_exists("Desktop Icon"):
		return
	for icon in frappe.get_all(
		"Desktop Icon", filters={"app": "crm", "icon_type": "App"}, fields=["name", "logo_url"]
	):
		if not icon.logo_url or icon.logo_url.startswith("/assets/crm/"):
			frappe.db.set_value("Desktop Icon", icon.name, "logo_url", BRAND_LOGO, update_modified=False)

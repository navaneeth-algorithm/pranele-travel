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

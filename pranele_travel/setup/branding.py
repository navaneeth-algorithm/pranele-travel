"""Show the Pranele name and logo on Frappe CRM screens.

Only fills the CRM brand settings when they are empty, so an admin's own choice is kept.
"""

import frappe

BRAND_NAME = "Pranele"
BRAND_LOGO = "/assets/pranele_travel/logo.svg"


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

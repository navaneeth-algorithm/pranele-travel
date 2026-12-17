"""Pranele is one app to the people who use it: Pranele CRM (/crm).

Frappe CRM and this app are both installed, but this app has no tile of its own on the apps
screen (see hooks.py). People land on the CRM after login. The Pranele CRM app (the pranele-crm
fork of Frappe CRM) has the travel pages in its own sidebar: quotes, trips, suppliers and the
rest open inside the CRM.
"""

import frappe

from pranele_travel.roles import HOME_APP

OLD_APP = "pranele_travel"
SETTINGS = "FCRM Settings"
MENU_FIELD = "dropdown_items"
MENU_PREFIX = "pranele_"


def setup_one_app():
	set_home_app()
	remove_travel_menu()


def set_home_app():
	"""Land on Pranele CRM after login. A default an admin chose is kept, except our old one:
	this app no longer has a tile, so Frappe could not send anyone to it."""
	if frappe.db.get_single_value("System Settings", "default_app") in (None, "", OLD_APP):
		frappe.db.set_single_value("System Settings", "default_app", HOME_APP)
	frappe.db.set_value("User", {"default_app": OLD_APP}, "default_app", HOME_APP, update_modified=False)


def remove_travel_menu():
	"""Take the travel rows out of the CRM's top-left menu.

	They opened the desk. The Pranele CRM app (the pranele-crm fork) has the travel pages in its
	own sidebar, in Sri's groups, so the menu keeps only the CRM's own items."""
	if not frappe.db.exists("DocType", SETTINGS):
		return
	settings = frappe.get_single(SETTINGS)
	rows = settings.get(MENU_FIELD)
	keep = [row for row in rows if not (row.name1 or "").startswith(MENU_PREFIX)]
	if len(keep) == len(rows):
		return
	settings.set(MENU_FIELD, keep)
	for idx, row in enumerate(keep, start=1):
		row.idx = idx
	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()

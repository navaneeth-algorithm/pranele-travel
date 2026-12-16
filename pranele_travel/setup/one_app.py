"""Pranele is one app to the people who use it: Pranele CRM (/crm).

Frappe CRM and this app are both installed, but this app has no tile of its own on the apps
screen (see hooks.py). People land on the CRM after login, and the CRM's menu (the Pranele name
at the top of its sidebar) has the travel screens: quotes, trips, suppliers and the rest. Those
open on the desk, whose sidebar leads back to the CRM.
"""

import frappe

from pranele_travel.roles import HOME_APP

OLD_APP = "pranele_travel"
SETTINGS = "FCRM Settings"
MENU_FIELD = "dropdown_items"
MENU_PREFIX = "pranele_"
MENU_END = "pranele_separator"

# (name1, label, desk route, lucide icon); in the order they show in the menu
TRAVEL_MENU = (
	("pranele_dashboard", "Travel dashboard", "/desk/pranele-travel", "layout-dashboard"),
	("pranele_quotes", "Quotes", "/desk/travel-quote", "file-text"),
	("pranele_price_requests", "Price requests", "/desk/price-request", "badge-indian-rupee"),
	("pranele_packages", "Tour packages", "/desk/tour-package", "package"),
	("pranele_trips", "Trips", "/desk/trip", "plane"),
	("pranele_bookings", "Booking requests", "/desk/booking-request", "calendar-check"),
	("pranele_suppliers", "Suppliers", "/desk/travel-supplier", "hotel"),
	("pranele_rates", "Rate contracts", "/desk/rate-contract", "receipt"),
)


def setup_one_app():
	set_home_app()
	add_travel_menu()


def set_home_app():
	"""Land on Pranele CRM after login. A default an admin chose is kept, except our old one:
	this app no longer has a tile, so Frappe could not send anyone to it."""
	if frappe.db.get_single_value("System Settings", "default_app") in (None, "", OLD_APP):
		frappe.db.set_single_value("System Settings", "default_app", HOME_APP)
	frappe.db.set_value("User", {"default_app": OLD_APP}, "default_app", HOME_APP, update_modified=False)


def add_travel_menu():
	"""Put the travel screens at the top of the CRM's menu, then a line, once.

	Items already there keep the place, and the hidden tick, an admin gave them; only their
	label, route and icon follow this app."""
	if not frappe.db.exists("DocType", SETTINGS):
		return
	settings = frappe.get_single(SETTINGS)
	rows = {row.name1: row for row in settings.get(MENU_FIELD)}
	new_rows = []
	for name1, label, route, icon in TRAVEL_MENU:
		values = {"label": label, "type": "Route", "route": route, "icon": icon, "open_in_new_window": 0}
		if name1 in rows:
			rows[name1].update(values)
		else:
			new_rows.append({"name1": name1, "is_standard": 0, **values})
	if MENU_END not in rows:
		# a line under the travel rows
		new_rows.append({"name1": MENU_END, "label": "", "type": "Separator", "is_standard": 0})
	if new_rows:
		# new travel rows go just above the line under the travel rows, or else at the very top
		end = next((i for i, row in enumerate(settings.get(MENU_FIELD)) if row.name1 == MENU_END), 0)
		for offset, values in enumerate(new_rows):
			settings.append(MENU_FIELD, values, end + offset)
	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()

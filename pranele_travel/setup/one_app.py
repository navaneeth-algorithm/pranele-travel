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

# (name1, label, desk route, lucide icon); in the order they show in the menu. A row with no
# route is a line. Grouped the way Sri works: sales and pricing (enquiry to approved quote),
# then trips, then suppliers. Enquiries and trip requests themselves are in the CRM's sidebar.
TRAVEL_MENU = (
	("pranele_dashboard", "Travel dashboard", "/desk/pranele-travel", "layout-dashboard"),
	("pranele_quotes", "Quotes", "/desk/travel-quote", "file-text"),
	("pranele_price_requests", "Price requests", "/desk/price-request", "badge-indian-rupee"),
	("pranele_packages", "Tour packages", "/desk/tour-package", "package"),
	("pranele_separator_trips", "", None, None),
	("pranele_trips", "Trips", "/desk/trip", "plane"),
	("pranele_bookings", "Booking requests", "/desk/booking-request", "calendar-check"),
	("pranele_concerns", "Traveller concerns", "/desk/trip-issue", "life-buoy"),
	("pranele_separator_suppliers", "", None, None),
	("pranele_suppliers", "Suppliers", "/desk/travel-supplier", "hotel"),
	("pranele_rates", "Rate contracts", "/desk/rate-contract", "receipt"),
	(MENU_END, "", None, None),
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


def menu_row(name1, label, route, icon):
	if route is None:
		return {"name1": name1, "label": "", "type": "Separator", "is_standard": 0}
	return {
		"name1": name1,
		"label": label,
		"type": "Route",
		"route": route,
		"icon": icon,
		"open_in_new_window": 0,
		"is_standard": 0,
	}


def add_travel_menu():
	"""Put the travel screens at the top of the CRM's menu, in their groups.

	The travel rows stay together where they are (at the very top the first time) and in this
	app's order. A row an admin hid stays hidden."""
	if not frappe.db.exists("DocType", SETTINGS):
		return
	settings = frappe.get_single(SETTINGS)
	rows = settings.get(MENU_FIELD)
	ours = [row for row in rows if (row.name1 or "").startswith(MENU_PREFIX)]
	hidden = {row.name1 for row in ours if row.hidden}
	wanted = [{**menu_row(*item), "hidden": int(item[0] in hidden)} for item in TRAVEL_MENU]
	together = bool(ours) and rows.index(ours[-1]) - rows.index(ours[0]) == len(ours) - 1
	if together and len(ours) == len(wanted) and all(
		all((row.get(key) or None) == (value or None) for key, value in values.items())
		for row, values in zip(ours, wanted, strict=True)
	):
		return
	at = rows.index(ours[0]) if ours else 0
	others = [row for row in rows if row not in ours]
	settings.set(MENU_FIELD, [])
	for row in others[:at]:
		settings.append(MENU_FIELD, row)
	for values in wanted:
		settings.append(MENU_FIELD, values)
	for row in others[at:]:
		settings.append(MENU_FIELD, row)
	# rows taken over from before keep their old place number otherwise
	for idx, row in enumerate(settings.get(MENU_FIELD), start=1):
		row.idx = idx
	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()

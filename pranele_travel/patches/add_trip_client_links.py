import frappe


def execute():
	"""Give trips made before itinerary approval their private client link."""
	for name in frappe.get_all("Trip", filters={"client_token": ("is", "not set")}, pluck="name"):
		frappe.db.set_value(
			"Trip", name, "client_token", frappe.generate_hash(length=32), update_modified=False
		)

import frappe

from pranele_travel.pranele_travel.doctype.travel_quote.travel_quote import client_link


def execute():
	"""Give quotes made before client links one link per quote, shared by its versions."""
	for quote in frappe.get_all(
		"Travel Quote",
		filters={"client_token": ("is", "not set")},
		fields=["name", "replaces"],
		order_by="version asc, creation asc",
	):
		token = (quote.replaces and frappe.db.get_value("Travel Quote", quote.replaces, "client_token")) or (
			frappe.generate_hash(length=32)
		)
		frappe.db.set_value(
			"Travel Quote",
			quote.name,
			{"client_token": token, "client_link": client_link(token)},
			update_modified=False,
		)

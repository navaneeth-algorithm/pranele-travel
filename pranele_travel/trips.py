"""Trips: one is made when a trip request (deal) is marked Won.

Won means the client agreed, not that they paid (Sri). Payments and invoices stay outside
the CRM; a trip only notes its invoice number.
"""

import frappe
from frappe import _

CLIENT_SCRIPT = "Pranele: trips button"
# The client's trips, on the trips page inside Pranele CRM.
CLIENT_JS = """class Contact {
	onLoad() {
		this.actions.push({
			label: __("Trips"),
			onClick: () => router.push({ path: "/trips", query: { client: this.doc.name } }),
		})
	}
}
"""


def is_won(status: str | None) -> bool:
	return bool(status) and frappe.db.get_value("CRM Deal Status", status, "type") == "Won"


def create_trip_on_won(deal, method=None):
	"""Make the deal's trip the first time it is marked Won; never a second one."""
	if not is_won(deal.status) or frappe.db.exists("Trip", {"deal": deal.name}):
		return
	quote = agreed_quote(deal.name)
	client = frappe.db.get_value(
		"CRM Contacts",
		{"parenttype": "CRM Deal", "parent": deal.name},
		"contact",
		order_by="is_primary desc, idx",
	)

	def pick(field):
		"""The agreed quote's value first, then the deal's."""
		return (quote.get(field) if quote else None) or deal.get(field)

	trip = frappe.get_doc(
		doctype="Trip",
		deal=deal.name,
		agency=deal.get("agency"),
		client=(quote.client if quote else None) or client,
		quote=quote.name if quote else None,
		selling_price=(quote.get(f"{(quote.accepted_option or 'Standard').lower()}_sell") if quote else None)
		or deal.get("deal_value"),
		destination=pick("destination"),
		travel_from=pick("travel_from"),
		travel_to=pick("travel_to"),
		adults=pick("adults"),
		children=pick("children"),
	)
	trip.insert(ignore_permissions=True)
	frappe.msgprint(_("Trip {0} created").format(trip.name), alert=True, indicator="green")
	return trip


def agreed_quote(deal: str):
	"""The accepted quote, or else the latest version that was not replaced."""
	for filters in ({"status": "Accepted"}, {"status": ("!=", "Replaced")}):
		name = frappe.db.get_value(
			"Travel Quote", {"deal": deal, **filters}, "name", order_by="version desc, creation desc"
		)
		if name:
			return frappe.get_doc("Travel Quote", name)
	return None


def setup_trips():
	"""A Trips button on the client page in Frappe CRM, listing that client's trips."""
	if frappe.db.exists("CRM Form Script", CLIENT_SCRIPT):
		frappe.db.set_value("CRM Form Script", CLIENT_SCRIPT, "script", CLIENT_JS)
		return
	frappe.get_doc(
		doctype="CRM Form Script", name=CLIENT_SCRIPT, dt="Contact", view="Form", enabled=1, script=CLIENT_JS
	).insert(ignore_permissions=True)

"""Won trip requests saved before their value came from the quote get it now, so the
dashboard's won and average values stop showing 0."""

import frappe

from pranele_travel.trips import agreed_quote, quote_price


def execute():
	won = frappe.get_all("CRM Deal Status", filters={"type": "Won"}, pluck="name")
	if not won:
		return
	for deal in frappe.get_all(
		"CRM Deal",
		filters={"status": ("in", won), "deal_value": ("in", (0, None))},
		pluck="name",
	):
		quote = agreed_quote(deal)
		if quote and quote_price(quote):
			frappe.db.set_value("CRM Deal", deal, "deal_value", quote_price(quote), update_modified=False)

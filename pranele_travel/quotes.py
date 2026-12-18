"""Quotes: the button on the trip request page that starts one, and the trip details it copies."""

import frappe

DEAL_SCRIPT = "Pranele: new quote button"
# The trip request page's New quote button (a CRM page controller): it opens the quotes page
# inside Pranele CRM with the create dialog, the trip request filled in.
DEAL_JS = """class CRMDeal {
	onLoad() {
		this.actions.push({
			group: __("Next Step"),
			buttonLabel: __("Next Step"),
			variant: "solid",
			items: [{
				label: __("New Quote"),
				icon: "file-text",
				onClick: () => router.push({ path: "/quotes", query: { new: "1", deal: this.doc.name } }),
			}],
		})
	}
}
"""


def setup_quotes():
	"""A button on the trip request (deal) page in Frappe CRM that starts a quote."""
	if frappe.db.exists("CRM Form Script", DEAL_SCRIPT):
		frappe.db.set_value("CRM Form Script", DEAL_SCRIPT, "script", DEAL_JS)
		return
	frappe.get_doc(
		doctype="CRM Form Script", name=DEAL_SCRIPT, dt="CRM Deal", view="Form", enabled=1, script=DEAL_JS
	).insert(ignore_permissions=True)


@frappe.whitelist()
def deal_details(deal: str) -> dict:
	"""What a new quote or price request copies from its trip request."""
	doc = frappe.get_doc("CRM Deal", deal)
	doc.check_permission("read")
	client = frappe.db.get_value(
		"CRM Contacts", {"parenttype": "CRM Deal", "parent": deal}, "contact", order_by="is_primary desc, idx"
	)
	return {
		"client": client,
		"destination": doc.get("destination"),
		"travel_from": doc.get("travel_from"),
		"travel_to": doc.get("travel_to"),
		"adults": doc.get("adults"),
		"children": doc.get("children"),
	}

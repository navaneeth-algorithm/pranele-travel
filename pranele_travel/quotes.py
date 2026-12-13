"""Quotes: the button on the trip request page that starts one."""

import frappe

DEAL_SCRIPT = "Pranele: new quote button"
DEAL_JS = """function setupForm({ doc }) {
	return {
		actions: [
			{
				label: __("New quote"),
				onClick: () => window.open("/desk/travel-quote/new?deal=" + encodeURIComponent(doc.name), "_blank"),
			},
		],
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

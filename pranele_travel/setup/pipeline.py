"""Travel deal stages and lost reasons.

Frappe CRM ships sales stages (Qualification, Demo/Making, ...) and software-sales lost
reasons. A travel agency works with: New, Quoted, Negotiating, Won and Lost. CRM's own
defaults are removed when no deal uses them, so they never show up in the stage menu.
"""

import frappe

DEAL_STATUSES = {
	"New": {"type": "Open", "color": "gray", "probability": 10},
	"Quoted": {"type": "Ongoing", "color": "blue", "probability": 40},
	"Negotiating": {"type": "Ongoing", "color": "orange", "probability": 70},
	"Won": {"type": "Won", "color": "green", "probability": 100},
	"Lost": {"type": "Lost", "color": "red", "probability": 0},
}

CRM_DEFAULT_DEAL_STATUSES = (
	"Qualification",
	"Demo/Making",
	"Proposal/Quotation",
	"Negotiation",
	"Ready to Close",
)

LOST_REASONS = {
	"Price too high": "The client found our price too high.",
	"Booked with another agency": "The client booked the trip somewhere else.",
	"Trip cancelled or postponed": "The client is not travelling for now.",
	"Dates or rooms not available": "We could not get the dates, rooms or vehicles the client wanted.",
	"No reply from client": "The client stopped answering.",
	"Visa or ID problem": "The client could not travel because of a visa, passport or ID problem.",
	# Frappe CRM asks for a note when the reason is "Other", so keep that name.
	"Other": "",
}

CRM_DEFAULT_LOST_REASONS = (
	"Pricing",
	"Competition",
	"Budget Constraints",
	"Missing Features",
	"Long Sales Cycle",
	"No Decision-Maker",
	"Unresponsive Prospect",
	"Poor Fit",
)


def execute():
	"""Patch entry point for sites that already have the app."""
	setup_pipeline()


def setup_pipeline():
	for position, (status, values) in enumerate(DEAL_STATUSES.items(), start=1):
		if frappe.db.exists("CRM Deal Status", status):
			doc = frappe.get_doc("CRM Deal Status", status)
		else:
			doc = frappe.new_doc("CRM Deal Status")
		doc.update({"deal_status": status, "position": position, **values})
		doc.save(ignore_permissions=True)

	for reason, description in LOST_REASONS.items():
		if not frappe.db.exists("CRM Lost Reason", reason):
			frappe.get_doc(doctype="CRM Lost Reason", lost_reason=reason, description=description).insert(
				ignore_permissions=True
			)

	remove_unused("CRM Deal Status", CRM_DEFAULT_DEAL_STATUSES, "status")
	remove_unused("CRM Lost Reason", CRM_DEFAULT_LOST_REASONS, "lost_reason")


def remove_unused(doctype, names, deal_field):
	"""Delete CRM's default entries that no deal uses; keep any that are in use."""
	for name in names:
		if frappe.db.exists(doctype, name) and not frappe.db.exists("CRM Deal", {deal_field: name}):
			frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)

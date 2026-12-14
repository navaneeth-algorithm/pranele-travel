"""The client's own page for a quote: see the latest version and earlier ones, and accept.

The page opens with a private token that every version of the quote shares, so an old link
always shows the latest version. Accepting marks the quote Accepted and the trip request Won,
which makes the trip. No payment is taken here.
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import getdate, now_datetime, nowdate

from pranele_travel.pranele_travel.doctype.travel_quote.travel_quote import OPTIONS


def quotes_for_token(token: str) -> list:
	"""Every version that shares this link, oldest first."""
	if not token or len(token) < 20:
		return []
	return frappe.get_all(
		"Travel Quote",
		filters={"client_token": token},
		fields=["name", "version", "status"],
		order_by="version asc, creation asc",
	)


def latest_quote(token: str):
	versions = quotes_for_token(token)
	current = [v for v in versions if v.status != "Replaced"]
	return frappe.get_doc("Travel Quote", (current or versions)[-1].name) if versions else None


def render_quote(doc) -> str:
	"""The quote as the client sees it in the PDF: what is included and the prices, no costs."""
	print_format = frappe.get_cached_doc("Print Format", "Pranele Quote")
	html = frappe.render_template(print_format.html, {"doc": doc})
	return f"<style>{print_format.css or ''}</style>{html}"


def public_quote_details(token: str, version: str | None = None) -> dict | None:
	"""What the client's page shows, or None when the link is not valid."""
	versions = quotes_for_token(token)
	if not versions:
		return None
	latest = latest_quote(token)
	shown = latest
	if version and version != latest.name and version in {v.name for v in versions}:
		shown = frappe.get_doc("Travel Quote", version)
	expired = bool(latest.valid_till and getdate(latest.valid_till) < getdate(nowdate()))
	agency = (
		frappe.db.get_value("Travel Agency", latest.agency, ["agency_name", "phone", "email"], as_dict=True)
		if latest.agency
		else None
	)
	return {
		"name": shown.name,
		"is_latest": shown.name == latest.name,
		"latest": latest.name,
		"html": render_quote(shown),
		"options": latest.options_in_use(),
		"status": latest.status,
		"accepted_option": latest.accepted_option,
		"can_accept": latest.status in ("Draft", "Sent") and not expired,
		"expired": expired and latest.status in ("Draft", "Sent"),
		"agency": agency or {},
		"versions": [
			{"name": v.name, "version": v.version or 1, "is_latest": v.name == latest.name} for v in versions
		],
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def accept_quote(token: str, option: str | None = None) -> dict:
	"""The client accepts the latest version of their quote."""
	details = public_quote_details(token)
	if not details:
		frappe.throw(_("This link is not valid"), frappe.PermissionError)
	if details["status"] == "Accepted":
		return {"ok": True, "already": True}
	if details["expired"]:
		frappe.throw(_("This quote has expired. Please ask the travel agency for a new one."))
	if not details["can_accept"]:
		frappe.throw(_("This quote can no longer be accepted. Please contact the travel agency."))
	options = details["options"]
	if len(options) == 1:
		option = options[0]
	elif option not in options:
		frappe.throw(_("Please choose one of the options"))

	quote = frappe.get_doc("Travel Quote", details["latest"])
	quote.db_set({"status": "Accepted", "accepted_option": option, "accepted_on": now_datetime()})
	quote.add_comment("Info", _("The client accepted the {0} option online").format(_(option)))
	if quote.deal:
		deal = frappe.get_doc("CRM Deal", quote.deal)
		if deal.status != "Won":
			deal.status = "Won"
			deal.flags.ignore_permissions = True
			deal.save()
	return {"ok": True}

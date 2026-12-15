"""Ask a hotel, taxi or guide to book a trip's service, and track their answer.

Each Booking Request belongs to a trip and one of the agency's suppliers. The supplier
gets a private link (no login) to confirm with their confirmation number or to decline;
answers taken by phone are typed in by staff. Requests still unanswered after the reply
time (Travel CRM Settings) are flagged as late so someone calls the supplier.
Paying suppliers is not part of this.
"""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, get_url, now_datetime

DEFAULT_REPLY_HOURS = 24


def reply_hours() -> int:
	return (
		cint(frappe.db.get_single_value("Travel CRM Settings", "booking_reply_hours")) or DEFAULT_REPLY_HOURS
	)


def reply_link(token: str) -> str:
	return get_url(f"/booking-reply?token={token}")


def booking_message(doc) -> str:
	agency = frappe.db.get_value("Travel Agency", doc.agency, "agency_name") if doc.agency else ""
	trip = frappe.db.get_value("Trip", doc.trip, ["destination", "adults", "children"], as_dict=True) or {}
	dates = frappe.format(doc.date_from, "Date")
	if doc.date_to:
		dates += " - " + frappe.format(doc.date_to, "Date")
	return _(
		"Hello, {agency} would like to book with you.\n\n"
		"Booking: {quantity} x {service}\nPlace: {place}\nDates: {dates}\n"
		"Guests: {adults} adults, {children} children\nDetails: {details}\n\n"
		"Please confirm with your confirmation number, or decline, by {reply_by} using this link:\n{link}"
	).format(
		agency=agency or _("A travel agency"),
		quantity=doc.quantity or 1,
		service=_(doc.service_type),
		place=trip.get("destination") or "-",
		dates=dates,
		adults=trip.get("adults") or 0,
		children=trip.get("children") or 0,
		details=doc.details or "-",
		reply_by=frappe.format(doc.reply_by, "Datetime"),
		link=doc.reply_link,
	)


def send_email(doc, email: str, message: str) -> bool:
	"""Email the request; False when the site has no outgoing email set up."""
	try:
		frappe.sendmail(
			recipients=[email],
			subject=_("Booking request {0}: {1}").format(doc.name, _(doc.service_type)),
			message=message.replace("\n", "<br>"),
			reference_doctype="Booking Request",
			reference_name=doc.name,
		)
		return True
	except frappe.OutgoingEmailError:
		if frappe.local.message_log:
			frappe.local.message_log.pop()
		return False


@frappe.whitelist()
def send_booking_request(booking_request: str) -> dict:
	"""Email the supplier the request and give a WhatsApp link for the ones without email."""
	doc = frappe.get_doc("Booking Request", booking_request)
	doc.check_permission("write")
	if doc.status != "Requested":
		frappe.throw(_("The supplier has already answered this request"))
	supplier = frappe.db.get_value(
		"Travel Supplier", doc.supplier, ["email", "whatsapp", "phone"], as_dict=True
	)
	message = booking_message(doc)
	emailed = bool(supplier.email) and send_email(doc, supplier.email, message)
	number = "".join(ch for ch in (supplier.whatsapp or supplier.phone or "") if ch.isdigit())
	return {
		"name": doc.name,
		"supplier_name": doc.supplier_name,
		"emailed": emailed,
		"reply_link": doc.reply_link,
		"whatsapp_link": f"https://wa.me/{number}?text={quote(message)}" if number else None,
	}


@frappe.whitelist()
def request_booking(
	trip: str,
	supplier: str,
	service_type: str,
	date_from: str | None = None,
	date_to: str | None = None,
	quantity: int = 1,
	details: str | None = None,
) -> dict:
	"""From the trip page: make the request and send it straight away."""
	frappe.get_doc("Trip", trip).check_permission("write")
	doc = frappe.get_doc(
		{
			"doctype": "Booking Request",
			"trip": trip,
			"supplier": supplier,
			"service_type": service_type,
			"date_from": date_from,
			"date_to": date_to,
			"quantity": cint(quantity) or 1,
			"details": details,
		}
	).insert()
	return send_booking_request(doc.name)


@frappe.whitelist()
def bookings_for_trip(trip: str) -> list[dict]:
	"""What the trip page shows: every booking request and where it stands."""
	frappe.get_doc("Trip", trip).check_permission("read")
	return frappe.get_list(
		"Booking Request",
		filters={"trip": trip},
		fields=[
			"name",
			"supplier_name",
			"service_type",
			"quantity",
			"date_from",
			"date_to",
			"status",
			"confirmation_number",
			"late",
		],
		order_by="date_from asc, creation asc",
	)


def get_booking_for_token(token: str):
	if not token or len(token) < 20:
		return None
	name = frappe.db.get_value("Booking Request", {"token": token}, "name")
	return frappe.get_doc("Booking Request", name) if name else None


def public_booking(token: str) -> dict | None:
	"""What the supplier sees: the booking, never the client's name or the prices."""
	doc = get_booking_for_token(token)
	if not doc:
		return None
	trip = frappe.db.get_value("Trip", doc.trip, ["destination", "adults", "children"], as_dict=True) or {}
	return {
		"agency_name": frappe.db.get_value("Travel Agency", doc.agency, "agency_name") if doc.agency else "",
		"supplier_name": doc.supplier_name,
		"service_type": _(doc.service_type),
		"quantity": doc.quantity or 1,
		"destination": trip.get("destination"),
		"adults": trip.get("adults") or 0,
		"children": trip.get("children") or 0,
		"date_from": doc.date_from,
		"date_to": doc.date_to,
		"details": doc.details,
		"reply_by": doc.reply_by,
		"status": doc.status,
		"confirmation_number": doc.confirmation_number,
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def reply_to_booking(
	token: str, answer: str, confirmation_number: str | None = None, notes: str | None = None
):
	"""The supplier's answer from their private link. A late answer is still taken."""
	doc = get_booking_for_token(token)
	if not doc:
		frappe.throw(_("This link is not valid"), frappe.PermissionError)
	if doc.status != "Requested":
		frappe.throw(_("You have already answered this request"))
	if answer not in ("Confirmed", "Declined"):
		frappe.throw(_("Please confirm or decline"))
	doc.status = answer
	doc.confirmation_number = (confirmation_number or "").strip()[:140] if answer == "Confirmed" else None
	doc.reply_notes = (notes or "")[:2000]
	doc.flags.ignore_permissions = True
	doc.save()
	notify_owner(
		doc,
		_("{0} {1} booking {2}").format(
			doc.supplier_name, _("confirmed") if answer == "Confirmed" else _("declined"), doc.name
		),
	)
	return {"ok": True}


def notify_owner(doc, subject: str):
	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"for_user": doc.owner,
			"type": "Alert",
			"document_type": "Booking Request",
			"document_name": doc.name,
			"subject": subject,
		}
	).insert(ignore_permissions=True)


def flag_late_replies():
	"""Hourly: requests still unanswered after their reply-by time are flagged, and
	whoever made them is told to call the supplier."""
	for row in frappe.get_all(
		"Booking Request",
		filters={"status": "Requested", "late": 0, "reply_by": ["<", now_datetime()]},
		fields=["name"],
	):
		doc = frappe.get_doc("Booking Request", row.name)
		doc.db_set("late", 1, update_modified=False)
		notify_owner(doc, _("No reply from {0} for booking {1}").format(doc.supplier_name, doc.name))

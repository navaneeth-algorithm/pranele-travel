"""Itinerary versions and the client's approval.

Every save that changes a trip's day plan keeps a copy as an Itinerary Version, with what changed
since the version before. Suppliers booked on a changed day are listed on the version, to be told.
The client opens a private link, sees the latest plan and what changed, and approves it.
"""

import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import get_url, now_datetime

DAY_FIELDS = ("day_date", "title", "places", "hotel", "transfers", "sightseeing", "meals", "notes", "photo")
# what a change line names; the longer fields are only said to have changed
SHORT_FIELDS = ("title", "hotel", "meals")
LABELS = {
	"title": "Plan",
	"places": "Places",
	"hotel": "Stay",
	"transfers": "Transfers",
	"sightseeing": "Sightseeing",
	"meals": "Meals",
	"notes": "Notes",
	"photo": "Photo",
}


def client_link(token: str) -> str:
	return get_url(f"/itinerary?token={token}")


def snapshot(trip) -> list[dict]:
	return [
		{field: (str(day.get(field)) if day.get(field) else "") for field in DAY_FIELDS}
		for day in trip.itinerary
	]


def day_label(day: dict, index: int) -> str:
	if day.get("day_date"):
		return frappe.format(day["day_date"], {"fieldtype": "Date"})
	return _("Day {0}").format(index + 1)


def compare(old: list[dict], new: list[dict]) -> list[dict]:
	"""What changed, day by day: [{"day_date", "label", "text"}]. Days are matched by date, or by
	position when they have none."""

	def key(day, index):
		return day.get("day_date") or f"#{index}"

	before = {key(d, i): (i, d) for i, d in enumerate(old)}
	after = {key(d, i): (i, d) for i, d in enumerate(new)}
	changes = []
	for k, (i, day) in after.items():
		label = day_label(day, i)
		if k not in before:
			changes.append({"day_date": day.get("day_date"), "label": label, "text": _("Day added")})
			continue
		old_day = before[k][1]
		parts = []
		for field in DAY_FIELDS[1:]:
			if (old_day.get(field) or "") == (day.get(field) or ""):
				continue
			name = _(LABELS[field])
			if field in SHORT_FIELDS and old_day.get(field) and day.get(field):
				parts.append(_("{0}: {1} → {2}").format(name, old_day[field], day[field]))
			elif field in SHORT_FIELDS and day.get(field):
				parts.append(_("{0}: {1}").format(name, day[field]))
			elif not day.get(field):
				parts.append(_("{0} removed").format(name))
			else:
				parts.append(_("{0} changed").format(name))
		if parts:
			changes.append({"day_date": day.get("day_date"), "label": label, "text": "; ".join(parts)})
	for k, (i, day) in before.items():
		if k not in after:
			changes.append(
				{"day_date": day.get("day_date"), "label": day_label(day, i), "text": _("Day removed")}
			)
	return sorted(changes, key=lambda c: c["day_date"] or "")


def suppliers_on(trip, changes: list[dict], old: list[dict], new: list[dict]) -> list[dict]:
	"""Suppliers to tell: those on the agreed quote for a changed day, and the stay named on it."""
	flags = {}
	days = {c["day_date"]: c["text"] for c in changes if c["day_date"]}
	if not days:
		return []
	if trip.quote:
		for line in frappe.get_all(
			"Quote Line",
			filters={"parent": trip.quote, "parenttype": "Travel Quote", "service_date": ("in", list(days))},
			fields=["supplier", "service_date"],
		):
			if line.supplier:
				flags[(line.supplier, str(line.service_date))] = days[str(line.service_date)]
	for day in [*old, *new]:
		if day.get("day_date") in days and day.get("hotel"):
			supplier = frappe.db.get_value(
				"Travel Supplier", {"supplier_name": day["hotel"], "agency": trip.agency}, "name"
			)
			if supplier:
				flags[(supplier, day["day_date"])] = days[day["day_date"]]
	return [
		{"supplier": supplier, "day_date": day, "what_changed": text[:140]}
		for (supplier, day), text in sorted(flags.items(), key=lambda item: item[0][1])
	]


def versions(trip: str) -> list:
	return frappe.get_all(
		"Itinerary Version",
		filters={"trip": trip},
		fields=["name", "version", "status", "approved_on", "changes", "days_json"],
		order_by="version asc",
	)


@frappe.whitelist()
def versions_for_trip(trip: str) -> list:
	"""The trip's itinerary versions, newest first, for the trip page's Itinerary versions
	window: what changed in each and which booked suppliers were to be told."""
	frappe.get_doc("Trip", trip).check_permission("read")
	rows = frappe.get_all(
		"Itinerary Version",
		filters={"trip": trip},
		fields=["name", "version", "status", "approved_on", "changes", "creation"],
		order_by="version desc",
	)
	for row in rows:
		row.suppliers_to_tell = [
			{
				"supplier_name": frappe.db.get_value("Travel Supplier", r.supplier, "supplier_name") or r.supplier,
				"day_date": r.day_date,
			}
			for r in frappe.get_all(
				"Itinerary Supplier Flag",
				filters={"parent": row.name, "parenttype": "Itinerary Version"},
				fields=["supplier", "day_date"],
				order_by="idx",
			)
		]
	return rows


def record_version(trip, method=None):
	"""Trip on_update: keep the day plan as a new version when it changed."""
	days = snapshot(trip)
	existing = versions(trip.name)
	last = existing[-1] if existing else None
	old = json.loads(last.days_json) if last else []
	if days == old or (not days and not last):
		return
	changes = compare(old, days) if last else []
	number = (last.version if last else 0) + 1
	version = frappe.get_doc(
		{
			"doctype": "Itinerary Version",
			"trip": trip.name,
			"agency": trip.agency,
			"version": number,
			"changes": "\n".join(f"{c['label']}: {c['text']}" for c in changes)
			if last
			else _("First itinerary"),
			"suppliers_to_tell": suppliers_on(trip, changes, old, days) if last else [],
			"days_json": json.dumps(days, indent=1),
		}
	)
	version.insert(ignore_permissions=True)
	for row in existing:
		if row.status == "Waiting for client":
			frappe.db.set_value("Itinerary Version", row.name, "status", "Replaced")
	trip.db_set(
		{"itinerary_version": number, "itinerary_status": "Waiting for client"}, update_modified=False
	)
	if version.suppliers_to_tell:
		names = ", ".join(
			sorted(
				{
					frappe.db.get_value("Travel Supplier", r.supplier, "supplier_name")
					for r in version.suppliers_to_tell
				}
			)
		)
		trip.add_comment("Info", _("Itinerary version {0}: tell {1} about the changes").format(number, names))


def trip_for_token(token: str):
	if not token or len(token) < 20:
		return None
	name = frappe.db.get_value("Trip", {"client_token": token}, "name")
	return frappe.get_doc("Trip", name) if name else None


def public_itinerary(token: str) -> dict | None:
	"""What the client's page shows, or None when the link is not valid."""
	trip = trip_for_token(token)
	if not trip:
		return None
	all_versions = versions(trip.name)
	current = next((v for v in reversed(all_versions) if v.status != "Replaced"), None)
	approved = [v for v in all_versions if v.status == "Approved"]
	last_approved = approved[-1] if approved else None
	# what changed since the client last approved: the changes of every later version
	since = [
		v
		for v in all_versions
		if v.version > (last_approved.version if last_approved else 1)
		and current
		and v.version <= current.version
	]
	agency = (
		frappe.db.get_value("Travel Agency", trip.agency, ["agency_name", "phone", "email"], as_dict=True)
		if trip.agency
		else None
	)
	return {
		"trip": trip.name,
		"destination": trip.destination,
		"travel_from": trip.travel_from,
		"travel_to": trip.travel_to,
		"intro": trip.itinerary_intro,
		"agency": agency or {},
		"version": current.version if current else None,
		"version_name": current.name if current else None,
		"status": current.status if current else None,
		"days": json.loads(current.days_json) if current else [],
		"changes": [line for v in since for line in (v.changes or "").splitlines()],
		"can_approve": bool(current and current.status == "Waiting for client"),
		"team": {
			str(row.day_date or ""): [
				f"{_(r.role)}: {trip.assignment_text(r)}"
				for r in trip.assignments
				if str(r.day_date or "") == str(row.day_date or "")
			]
			for row in trip.assignments
		},
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def approve_itinerary(token: str, version: str) -> dict:
	"""The client approves the itinerary version they were shown."""
	details = public_itinerary(token)
	if not details:
		frappe.throw(_("This link is not valid"), frappe.PermissionError)
	if details["version_name"] != version:
		frappe.throw(_("The itinerary was changed since you opened it. Please reload the page."))
	if details["status"] == "Approved":
		return {"ok": True, "already": True}
	if not details["can_approve"]:
		frappe.throw(_("This itinerary can't be approved now. Please contact the travel agency."))
	frappe.db.set_value("Itinerary Version", version, {"status": "Approved", "approved_on": now_datetime()})
	trip = frappe.get_doc("Trip", details["trip"])
	trip.db_set("itinerary_status", "Approved", update_modified=False)
	trip.add_comment("Info", _("The client approved itinerary version {0} online").format(details["version"]))
	return {"ok": True}

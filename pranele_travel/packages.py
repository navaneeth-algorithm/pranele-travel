"""Ready-made tour packages: start a trip's itinerary or a quote from one.

Both copy from the package, so changing the trip or quote never changes the package.
"""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate

from pranele_travel.pranele_travel.doctype.rate_contract.rate_contract import find_rate

DAY_FIELDS = ("title", "places", "hotel", "transfers", "sightseeing", "meals", "notes", "photo")


def get_package(package: str, agency: str | None):
	frappe.has_permission("Tour Package", "read", package, throw=True)
	pkg = frappe.get_doc("Tour Package", package)
	if agency and pkg.agency != agency:
		frappe.throw(_("Package {0} belongs to another agency").format(package), frappe.PermissionError)
	return pkg


def get_target(doctype: str, name: str):
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	return doc


@frappe.whitelist()
def fill_trip(trip: str, package: str) -> str:
	"""Replace the trip's day plan with the package's, dated from the trip's start."""
	doc = get_target("Trip", trip)
	pkg = get_package(package, doc.agency)
	doc.package = pkg.name
	doc.set("itinerary", [])
	for day in pkg.days:
		row = {field: day.get(field) for field in DAY_FIELDS}
		if doc.travel_from:
			row["day_date"] = add_days(getdate(doc.travel_from), day.day_number - 1)
		doc.append("itinerary", row)
	if pkg.description and not doc.itinerary_intro:
		doc.itinerary_intro = pkg.description
	if not doc.destination:
		doc.destination = pkg.destination
	doc.save()
	return doc.name


@frappe.whitelist()
def fill_quote(quote: str, package: str) -> dict:
	"""Add the package to the quote as lines.

	A fixed-price package is one line at its price per person. A package priced from supplier
	rates adds a line for each inclusion with its contract rate; an inclusion with no rate is
	added for the agent to price by hand, and is listed in the answer.
	"""
	doc = get_target("Travel Quote", quote)
	pkg = get_package(package, doc.agency)
	doc.package = pkg.name
	to_price = []
	if pkg.pricing == "Fixed price":
		doc.append(
			"lines",
			{
				"option": "All",
				"service_type": "Other",
				"description": _("Package: {0}").format(pkg.package_name),
				"price_source": "By hand",
				"per_traveller": 1,
				"qty_per_traveller": 1,
				"unit_cost": flt(pkg.price_per_person),
				# the package price is what the client pays
				"own_margin": 1,
				"margin_percent": 0,
			},
		)
	else:
		for item in pkg.inclusions:
			day = add_days(getdate(doc.travel_from), (item.day or 1) - 1) if doc.travel_from else None
			line = {
				"option": "All",
				"service_type": item.service_type,
				"description": item.description,
				"supplier": item.supplier,
				"service_date": day,
				"qty": flt(item.qty or 1),
				"per_traveller": item.per_traveller,
				"qty_per_traveller": flt(item.qty or 1),
				"price_source": "By hand",
			}
			rate = {"found": False}
			if item.supplier and day:
				rate = find_rate(item.supplier, item.service_type, str(day), item.description)
				if not rate["found"] and rate["reason"] == "no_rate" and item.description:
					rate = find_rate(item.supplier, item.service_type, str(day))
			if rate["found"]:
				line["price_source"] = "Rate contract"
			else:
				to_price.append(item.description or item.service_type)
			doc.append("lines", line)
	doc.save()
	return {"name": doc.name, "to_price": to_price}

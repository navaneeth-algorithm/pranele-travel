"""Demo records for showing Pranele, for example in a demo video. Not for a site real agencies use.

Make them:    bench --site <site> execute pranele_travel.setup.demo.make_demo
For an agency of your own:
              bench --site <site> execute pranele_travel.setup.demo.make_demo --kwargs "{'agency': 'My Agency'}"
Remove them:  bench --site <site> execute pranele_travel.setup.demo.remove_demo

Everything made here carries the tag "Demo", which is how remove_demo finds it. Dates count
from today, so the trips are always a few weeks ahead.

What it makes, as one story in Coorg:
- a new enquiry from Priya Sharma on WhatsApp, a family of three;
- a trip request from Arjun Nair of the Nair family (his sister Meera is a client too), a family
  of four, with a taxi price asked from a supplier,
  the supplier's offer, and a quote with Budget, Standard and Premium options ready to send;
- the suppliers behind it (a homestay, a hotel, a resort, a taxi firm) with rate contracts;
- a ready-made "Coorg weekend getaway" package.
"""

import frappe
from frappe import _
from frappe.utils import add_days, today

DEMO_TAG = "Demo"
DEMO_AGENCY = "Pranele Demo Travels"

# Removed in this order, so nothing is removed while another demo record still links to it.
REMOVE_ORDER = (
	"Travel Quote",
	"Supplier Offer",
	"Price Request",
	"Trip",
	"CRM Deal",
	"CRM Lead",
	"Contact",
	"CRM Organization",
	"Tour Package",
	"Rate Contract",
	"Travel Supplier",
	"Travel Agency",
)

SUPPLIERS = (
	# name, type, rate per night or day
	("Misty Woods Homestay", "Homestay", "Room", 3200),
	("Madikeri Heritage Hotel", "Hotel", "Room", 5400),
	("Coorg Hills Resort", "Resort", "Room", 9800),
	("Kodagu Cabs", "Taxi", "Taxi per day", 3000),
)

PACKAGE_DAYS = (
	("Arrive in Madikeri", "Madikeri", "Pick-up from Mysuru, check in, evening at Raja's Seat", "None"),
	(
		"Waterfalls and coffee",
		"Abbey Falls, coffee estate",
		"Abbey Falls, guided coffee estate walk",
		"Breakfast",
	),
	(
		"Elephants and the river",
		"Dubare, Kushalnagar",
		"Dubare elephant camp, Golden Temple at Bylakuppe",
		"Breakfast",
	),
	("Leave Coorg", "Madikeri", "Breakfast, drop at Mysuru", "Breakfast"),
)


def demo_exists() -> bool:
	return bool(frappe.db.exists("Tag Link", {"tag": DEMO_TAG}))


@frappe.whitelist(methods=["POST"])
def make_demo(agency: str | None = None) -> str:
	"""Make the demo records, once. Returns the agency they belong to."""
	frappe.only_for("System Manager")
	if demo_exists():
		frappe.throw(_("The demo records are already there. Run remove_demo first to make them again."))
	if not frappe.db.exists("Tag", DEMO_TAG):
		frappe.get_doc(doctype="Tag", name=DEMO_TAG).insert(ignore_permissions=True)

	if agency:
		if not frappe.db.exists("Travel Agency", agency):
			frappe.throw(_("There is no agency {0}").format(agency))
	else:
		agency = (
			frappe.db.exists("Travel Agency", DEMO_AGENCY)
			or tagged(
				frappe.get_doc(doctype="Travel Agency", agency_name=DEMO_AGENCY, phone="+91 80000 00000")
			).name
		)

	suppliers, contracts = make_suppliers(agency)
	make_package(agency)
	make_enquiry(agency)
	make_trip_request(agency, suppliers, contracts)
	frappe.db.commit()
	return agency


@frappe.whitelist(methods=["POST"])
def remove_demo() -> int:
	"""Remove every record tagged Demo. Returns how many were removed."""
	frappe.only_for("System Manager")
	tagged_docs = frappe.get_all(
		"Tag Link", filters={"tag": DEMO_TAG}, fields=["document_type", "document_name"]
	)
	order = {doctype: i for i, doctype in enumerate(REMOVE_ORDER)}
	tagged_docs.sort(key=lambda d: order.get(d.document_type, -1))
	removed = 0
	for row in tagged_docs:
		if frappe.db.exists(row.document_type, row.document_name):
			frappe.delete_doc(row.document_type, row.document_name, force=True, ignore_permissions=True)
			removed += 1
		frappe.db.delete("Tag Link", {"document_type": row.document_type, "document_name": row.document_name})
	frappe.db.commit()
	return removed


def tagged(doc):
	"""Insert the record and tag it Demo."""
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.add_tag(DEMO_TAG)
	return doc


def make_suppliers(agency: str):
	suppliers, contracts = {}, {}
	for name, supplier_type, service_type, rate in SUPPLIERS:
		supplier = tagged(
			frappe.get_doc(
				doctype="Travel Supplier",
				supplier_name=name,
				supplier_type=supplier_type,
				city="Madikeri",
				district="Kodagu",
				state="Karnataka",
				phone="+91 90000 0000" + str(len(suppliers) + 1),
				agency=agency,
			)
		)
		line = {"service_type": service_type, "rate": rate}
		if service_type == "Room":
			line.update(description="Family room", meal_plan="CP (breakfast)")
		contract = tagged(
			frappe.get_doc(
				doctype="Rate Contract",
				supplier=supplier.name,
				valid_from=today(),
				valid_to=add_days(today(), 365),
				rates=[line],
				agency=agency,
			)
		)
		suppliers[supplier_type] = supplier.name
		contracts[supplier_type] = contract.name
	return suppliers, contracts


def make_package(agency: str):
	return tagged(
		frappe.get_doc(
			doctype="Tour Package",
			package_name="Coorg weekend getaway",
			destination="Coorg",
			active=1,
			nights=3,
			pricing="Fixed price",
			price_per_person=12500,
			description="Three easy days in the hills of Coorg: waterfalls, coffee estates and elephants.",
			days=[
				{"day_number": i, "title": title, "places": places, "sightseeing": sights, "meals": meals}
				for i, (title, places, sights, meals) in enumerate(PACKAGE_DAYS, start=1)
			],
			exclusions="Flights and trains, entry tickets, lunch and dinner",
			agency=agency,
		)
	)


def source(name: str) -> str | None:
	return name if frappe.db.exists("CRM Lead Source", name) else None


def make_enquiry(agency: str):
	"""A new enquiry, as it comes in: a person, no company."""
	return tagged(
		frappe.get_doc(
			doctype="CRM Lead",
			first_name="Priya",
			last_name="Sharma",
			mobile_no="+91 98450 11111",
			email="priya.sharma@example.com",
			source=source("WhatsApp"),
			destination="Coorg",
			travel_from=add_days(today(), 45),
			travel_to=add_days(today(), 48),
			adults=2,
			children=1,
			budget=45000,
			agency=agency,
		)
	)


def make_trip_request(agency: str, suppliers: dict, contracts: dict):
	"""A trip request a few steps further on: suppliers asked, an offer in, a quote ready."""
	travel_from = add_days(today(), 30)
	# the account is the family: several people of one family book trips over the years (Sri)
	family = tagged(
		frappe.get_doc(doctype="CRM Organization", organization_name="Nair family", agency=agency)
	)
	tagged(
		frappe.get_doc(
			doctype="Contact",
			first_name="Meera",
			last_name="Nair",
			company_name=family.name,
			email_ids=[{"email_id": "meera.nair@example.com", "is_primary": 1}],
			agency=agency,
		)
	)
	client = tagged(
		frappe.get_doc(
			doctype="Contact",
			first_name="Arjun",
			last_name="Nair",
			company_name=family.name,
			email_ids=[{"email_id": "arjun.nair@example.com", "is_primary": 1}],
			phone_nos=[{"phone": "+91 98860 22222", "is_primary_mobile_no": 1}],
			agency=agency,
		)
	)
	deal = tagged(
		frappe.get_doc(
			doctype="CRM Deal",
			organization=family.name,
			contacts=[{"contact": client.name, "is_primary": 1}],
			source=source("Phone"),
			destination="Coorg",
			travel_from=travel_from,
			travel_to=add_days(travel_from, 3),
			adults=2,
			children=2,
			budget=60000,
			agency=agency,
		)
	)
	request = tagged(
		frappe.get_doc(
			doctype="Price Request",
			deal=deal.name,
			service_type="Taxi per day",
			destination="Coorg",
			date_from=travel_from,
			date_to=add_days(travel_from, 3),
			adults=2,
			children=2,
			details="Toyota Innova for 4 days, pick-up and drop at Mysuru",
			suppliers=[{"supplier": suppliers["Taxi"]}],
			agency=agency,
		)
	)
	offer = tagged(
		frappe.get_doc(
			doctype="Supplier Offer",
			price_request=request.name,
			supplier=suppliers["Taxi"],
			price=11500,
			received_via="WhatsApp",
			agency=agency,
		)
	)
	room = {"service_type": "Room", "price_source": "Rate contract", "qty": 3}
	return tagged(
		frappe.get_doc(
			doctype="Travel Quote",
			deal=deal.name,
			client=client.name,
			margin_percent=12,
			lines=[
				{
					**room,
					"option": "Budget",
					"supplier": suppliers["Homestay"],
					"description": "Family room, homestay",
				},
				{
					**room,
					"option": "Standard",
					"supplier": suppliers["Hotel"],
					"description": "Family room, hotel",
				},
				{
					**room,
					"option": "Premium",
					"supplier": suppliers["Resort"],
					"description": "Family room, resort",
				},
				{
					"option": "All",
					"service_type": "Taxi per day",
					"description": "Innova with driver, 4 days",
					"supplier": suppliers["Taxi"],
					"price_source": "Supplier offer",
					"supplier_offer": offer.name,
				},
				{
					"option": "All",
					"service_type": "Guide per day",
					"description": "Local guide for sightseeing",
					"qty": 2,
					"unit_cost": 1500,
				},
			],
			agency=agency,
		)
	)

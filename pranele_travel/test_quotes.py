import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.pranele_travel.doctype.rate_contract.test_rate_contract import make_contract, room
from pranele_travel.pranele_travel.doctype.travel_quote.travel_quote import (
	get_versions,
	new_version,
	set_status,
)
from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import (
	make_agency,
	make_supplier,
)
from pranele_travel.test_roles import make_user


class QuoteTestCase(IntegrationTestCase):
	"""One agency with a trip request, a hotel on contract and a taxi offer."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.owner = make_user("owner.qt@example.com")
		self.staff = make_user("staff.qt@example.com")
		self.agency = make_agency("Quotes Agency", self.owner, self.staff).name
		self.deal = frappe.get_doc(
			doctype="CRM Deal",
			destination="Coorg",
			travel_from="2027-01-10",
			travel_to="2027-01-13",
			adults=2,
			children=2,
			agency=self.agency,
		).insert(ignore_permissions=True)
		frappe.set_user(self.staff)
		self.hotel = make_supplier("Coorg Hills Resort", "Hotel", "Madikeri").name
		self.taxi = make_supplier("Kodagu Cabs", "Taxi", "Madikeri").name
		make_contract(self.hotel, "2026-10-01", "2027-03-31", [room(4500)])
		request = frappe.get_doc(
			doctype="Price Request",
			service_type="Taxi per day",
			details="Innova for 3 days",
			destination="Coorg",
			date_from="2027-01-10",
			suppliers=[{"supplier": self.taxi}],
		).insert()
		self.taxi_offer = frappe.get_doc(
			doctype="Supplier Offer", price_request=request.name, supplier=self.taxi, price=9000
		).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def quote(self, lines, **kwargs):
		kwargs.setdefault("margin_percent", 12)
		return frappe.get_doc(doctype="Travel Quote", deal=self.deal.name, lines=lines, **kwargs).insert()

	def family_lines(self):
		return [
			{
				"service_type": "Room",
				"description": "Deluxe room",
				"supplier": self.hotel,
				"price_source": "Rate contract",
				"qty": 3,
			},
			{
				"service_type": "Taxi per day",
				"price_source": "Supplier offer",
				"supplier_offer": self.taxi_offer.name,
			},
			{"service_type": "Guide per day", "description": "Local guide", "qty": 2, "unit_cost": 1500},
		]


class TestTravelQuote(QuoteTestCase):
	def test_family_of_four_totals(self):
		quote = self.quote(self.family_lines())
		hotel, taxi, guide = quote.lines
		self.assertEqual((hotel.unit_cost, hotel.cost), (4500, 13500))
		self.assertTrue(hotel.rate_contract)
		self.assertEqual((taxi.supplier, taxi.cost), (self.taxi, 9000))
		self.assertEqual(guide.cost, 3000)
		self.assertEqual(quote.standard_cost, 25500)
		self.assertEqual(quote.standard_sell, 28560)
		self.assertEqual(quote.standard_margin, 3060)
		self.assertEqual(quote.standard_per_person, 7140)

	def test_quote_filled_from_trip_request(self):
		quote = self.quote(self.family_lines())
		self.assertEqual(
			(quote.destination, str(quote.travel_from), quote.adults, quote.children, quote.agency),
			("Coorg", "2027-01-10", 2, 2, self.agency),
		)

	def test_line_margin_beats_quote_margin(self):
		quote = self.quote(
			[
				{"service_type": "Other", "qty": 1, "unit_cost": 1000, "own_margin": 1, "margin_percent": 20},
				{"service_type": "Other", "qty": 1, "unit_cost": 500, "own_margin": 1, "margin_percent": 0},
			]
		)
		self.assertEqual(quote.lines[0].sell_price, 1200)
		self.assertEqual(quote.lines[1].sell_price, 500)

	def test_three_options_side_by_side(self):
		quote = self.quote(
			[
				{"option": "Budget", "service_type": "Room", "qty": 3, "unit_cost": 3000},
				{"option": "Standard", "service_type": "Room", "qty": 3, "unit_cost": 4500},
				{"option": "Premium", "service_type": "Room", "qty": 3, "unit_cost": 8000},
				{"option": "All", "service_type": "Taxi per day", "qty": 1, "unit_cost": 9000},
			],
			margin_percent=10,
		)
		self.assertEqual((quote.budget_cost, quote.standard_cost, quote.premium_cost), (18000, 22500, 33000))
		self.assertEqual(quote.premium_sell, 36300)
		self.assertEqual(quote.budget_per_person, 4950)
		self.assertEqual(quote.options_in_use(), ["Budget", "Standard", "Premium"])

	def test_missing_contract_rate_asks_for_a_hand_price(self):
		with self.assertRaisesRegex(frappe.ValidationError, "by hand"):
			self.quote(
				[
					{
						"service_type": "Room",
						"supplier": self.hotel,
						"price_source": "Rate contract",
						"service_date": "2027-06-01",
					}
				]
			)

	def test_rate_looked_up_again_when_date_changes(self):
		make_contract(self.hotel, "2027-04-01", "2027-06-30", [room(3000)])
		quote = self.quote(self.family_lines())
		self.assertEqual(quote.lines[0].unit_cost, 4500)
		quote.lines[0].service_date = "2027-05-01"
		quote.save()
		self.assertEqual(quote.lines[0].unit_cost, 3000)

	def test_blackout_message_said_once(self):
		make_contract(
			self.hotel,
			"2027-04-01",
			"2027-06-30",
			[room(3000)],
			[{"from_date": "2027-05-01", "to_date": "2027-05-02", "reason": "Festival"}],
		)
		with self.assertRaises(frappe.ValidationError) as caught:
			self.quote(
				[
					{
						"service_type": "Room",
						"supplier": self.hotel,
						"price_source": "Rate contract",
						"service_date": "2027-05-01",
					}
				]
			)
		self.assertEqual(str(caught.exception).lower().count("ask the supplier"), 1)

	def test_other_agencys_supplier_refused(self):
		frappe.set_user("Administrator")
		other_owner = make_user("owner.qt2@example.com")
		make_agency("Quotes Agency 2", other_owner, make_user("staff.qt2@example.com"))
		frappe.set_user(other_owner)
		stranger = make_supplier("Far Away Hotel", "Hotel", "Ooty").name
		frappe.set_user(self.staff)
		with self.assertRaises(frappe.PermissionError):
			self.quote([{"service_type": "Room", "supplier": stranger, "qty": 1, "unit_cost": 100}])

	def test_other_agency_cannot_see_quote(self):
		quote = self.quote(self.family_lines())
		frappe.set_user("Administrator")
		other = make_user("staff.qt3@example.com")
		make_agency("Quotes Agency 3", make_user("owner.qt3@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Travel Quote", "read", quote.name))


class TestQuoteVersions(QuoteTestCase):
	def test_new_version_keeps_the_old_one(self):
		v1 = self.quote(self.family_lines())
		v2 = frappe.get_doc("Travel Quote", new_version(v1.name))
		v2.lines[2].unit_cost = 2000
		v2.save()
		v1.reload()
		self.assertEqual((v1.status, v1.replaced_by, v1.version), ("Replaced", v2.name, 1))
		self.assertEqual((v2.status, v2.replaces, v2.version), ("Draft", v1.name, 2))
		self.assertEqual(v1.lines[2].unit_cost, 1500)
		self.assertEqual(v1.standard_cost, 25500)
		self.assertEqual(v2.standard_cost, 26500)

	def test_replaced_version_cannot_change(self):
		v1 = self.quote(self.family_lines())
		new_version(v1.name)
		v1.reload()
		v1.notes = "late change"
		with self.assertRaisesRegex(frappe.ValidationError, "was replaced"):
			v1.save()
		with self.assertRaises(frappe.ValidationError):
			new_version(v1.name)

	def test_versions_listed_in_order(self):
		v1 = self.quote(self.family_lines())
		v2 = new_version(v1.name)
		v3 = new_version(v2)
		listed = get_versions(v2)
		self.assertEqual([v["name"] for v in listed], [v1.name, v2, v3])
		self.assertEqual([v["status"] for v in listed], ["Replaced", "Replaced", "Draft"])

	def test_status_changes(self):
		quote = self.quote(self.family_lines())
		set_status(quote.name, "Sent")
		set_status(quote.name, "Accepted")
		self.assertEqual(frappe.db.get_value("Travel Quote", quote.name, "status"), "Accepted")
		with self.assertRaises(frappe.ValidationError):
			set_status(quote.name, "Sent")


class TestDealDetails(QuoteTestCase):
	def test_new_quote_copies_trip_details(self):
		from pranele_travel.quotes import deal_details

		frappe.set_user(self.owner)
		details = deal_details(self.deal.name)
		self.assertEqual(
			(details["destination"], str(details["travel_from"]), details["adults"], details["children"]),
			("Coorg", "2027-01-10", 2, 2),
		)

	def test_other_agency_cannot_read_trip_details(self):
		from pranele_travel.quotes import deal_details

		frappe.set_user("Administrator")
		other = make_user("staff.qt4@example.com")
		make_agency("Quotes Agency 4", make_user("owner.qt4@example.com"), other)
		frappe.set_user(other)
		with self.assertRaises(frappe.PermissionError):
			deal_details(self.deal.name)

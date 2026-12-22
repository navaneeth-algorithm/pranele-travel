import frappe

from pranele_travel.pranele_travel.doctype.travel_quote.travel_quote import new_version, set_status
from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import make_agency
from pranele_travel.test_quotes import QuoteTestCase
from pranele_travel.test_roles import make_user


class TestTrips(QuoteTestCase):
	def mark_won(self):
		frappe.set_user("Administrator")
		deal = frappe.get_doc("CRM Deal", self.deal.name)
		deal.status = "Won"
		deal.save(ignore_permissions=True)
		frappe.set_user(self.staff)
		return deal

	def trips(self):
		return frappe.get_all("Trip", filters={"deal": self.deal.name}, pluck="name")

	def test_won_creates_one_trip(self):
		v1 = self.quote(self.family_lines())
		v2 = new_version(v1.name)
		quote = frappe.get_doc("Travel Quote", v2)
		quote.update({"travel_from": "2027-01-15", "travel_to": "2027-01-17", "adults": 3})
		quote.save()
		set_status(v2, "Accepted")
		self.mark_won()
		trips = self.trips()
		self.assertEqual(len(trips), 1)
		trip = frappe.get_doc("Trip", trips[0])
		self.assertEqual(trip.quote, v2)
		self.assertEqual(trip.selling_price, quote.standard_sell)
		self.assertEqual(str(trip.travel_to), "2027-01-17")
		self.assertEqual(
			(trip.destination, str(trip.travel_from), trip.adults, trip.children, trip.agency, trip.status),
			("Coorg", "2027-01-15", 3, 2, self.agency, "Planned"),
		)
		# marking Won again does not make a second trip
		deal = frappe.get_doc("CRM Deal", self.deal.name)
		deal.status = "Negotiating"
		deal.save(ignore_permissions=True)
		self.mark_won()
		self.assertEqual(len(self.trips()), 1)

	def test_won_takes_the_quote_value(self):
		quote = self.quote(self.family_lines())
		set_status(quote.name, "Accepted")
		self.assertFalse(frappe.db.get_value("CRM Deal", self.deal.name, "deal_value"))
		deal = self.mark_won()
		self.assertTrue(quote.standard_sell)
		self.assertEqual(deal.deal_value, quote.standard_sell)

	def test_won_keeps_a_typed_value(self):
		self.quote(self.family_lines())
		frappe.db.set_value("CRM Deal", self.deal.name, "deal_value", 12345)
		self.assertEqual(self.mark_won().deal_value, 12345)

	def test_no_trip_until_won(self):
		frappe.set_user("Administrator")
		deal = frappe.get_doc("CRM Deal", self.deal.name)
		deal.status = "Quoted"
		deal.save(ignore_permissions=True)
		self.assertEqual(self.trips(), [])

	def test_other_agency_cannot_see_trip(self):
		self.mark_won()
		trip = self.trips()[0]
		frappe.set_user("Administrator")
		other = make_user("staff.tr2@example.com")
		make_agency("Trips Agency 2", make_user("owner.tr2@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Trip", "read", trip))
		frappe.set_user(self.staff)
		self.assertTrue(frappe.has_permission("Trip", "read", trip))


class TestItinerary(QuoteTestCase):
	def make_trip(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Travel Agency", self.agency, "logo", "/files/quotes-agency-logo.png")
		trip = frappe.get_doc(
			doctype="Trip",
			deal=self.deal.name,
			agency=self.agency,
			destination="Coorg",
			travel_from="2027-01-10",
			travel_to="2027-01-12",
			adults=1,
			children=2,
			selling_price=98765,
			itinerary=[
				{"day_date": "2027-01-10", "title": "Arrive in Madikeri", "hotel": "Coorg Hills Resort"},
				{"day_date": "2027-01-11", "title": "Abbey Falls", "sightseeing": "Abbey Falls\nRaja's Seat"},
				{"day_date": "2027-01-12", "title": "Head home", "meals": "Breakfast"},
			],
		).insert(ignore_permissions=True)
		frappe.set_user(self.owner)
		return trip

	def test_pdf_has_days_and_logo_but_no_prices(self):
		trip = self.make_trip()
		html = frappe.get_print("Trip", trip.name, "Pranele Itinerary", no_letterhead=1)
		for text in (
			"Arrive in Madikeri",
			"Abbey Falls",
			"Raja&#39;s Seat",
			"Day 3",
			"quotes-agency-logo.png",
			"Quotes Agency",
			"1 adult, 2 children",
		):
			self.assertIn(text, html)
		self.assertNotIn("98,765", html)
		self.assertNotIn("98765", html)

	def test_other_agency_cannot_print(self):
		trip = self.make_trip()
		frappe.set_user("Administrator")
		other = make_user("staff.it2@example.com")
		make_agency("Itinerary Agency 2", make_user("owner.it2@example.com"), other)
		frappe.set_user(other)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_print("Trip", trip.name, "Pranele Itinerary")

	def test_days_table_fits_the_date_and_meals(self):
		# Pixels a full date and "Breakfast and dinner" need in the CRM's grid, which shares about
		# 700 pixels between the columns.
		for doctype, needed in (
			("Itinerary Day", {"day_date": 116, "meals": 167}),
			("Package Day", {"meals": 167}),
		):
			columns = {f.fieldname: f.columns for f in frappe.get_meta(doctype).fields if f.in_list_view}
			for fieldname, pixels in needed.items():
				with self.subTest(doctype=doctype, fieldname=fieldname):
					width = 700 * columns[fieldname] / sum(columns.values())
					self.assertGreaterEqual(width, pixels)

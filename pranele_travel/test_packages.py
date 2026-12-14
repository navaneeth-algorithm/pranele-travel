import frappe

from pranele_travel.packages import fill_quote, fill_trip
from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import make_agency
from pranele_travel.test_quotes import QuoteTestCase
from pranele_travel.test_roles import make_user


class TestTourPackages(QuoteTestCase):
	def package(self, **kwargs):
		values = {
			"doctype": "Tour Package",
			"package_name": "Coorg 2 nights",
			"destination": "Coorg",
			"price_per_person": 8000,
			"description": "Coffee estates and waterfalls.",
			"days": [
				{"title": "Arrive in Madikeri", "hotel": "Coorg Hills Resort"},
				{"title": "Abbey Falls", "sightseeing": "Abbey Falls, Raja's Seat"},
				{"title": "Leave after breakfast", "meals": "Breakfast"},
			],
		}
		values.update(kwargs)
		return frappe.get_doc(values).insert()

	def trip(self):
		frappe.set_user("Administrator")
		trip = frappe.get_doc(
			doctype="Trip",
			deal=self.deal.name,
			agency=self.agency,
			travel_from="2027-01-10",
			travel_to="2027-01-12",
			itinerary=[{"day_date": "2027-01-10", "title": "Old plan"}],
		).insert(ignore_permissions=True)
		frappe.set_user(self.staff)
		return trip

	def test_package_days_and_agency(self):
		package = self.package()
		self.assertEqual(package.agency, self.agency)
		self.assertEqual(package.nights, 2)
		self.assertEqual([d.day_number for d in package.days], [1, 2, 3])

	def test_trip_from_package_leaves_package_unchanged(self):
		package = self.package()
		trip = self.trip()
		fill_trip(trip.name, package.name)
		trip.reload()
		self.assertEqual(trip.package, package.name)
		self.assertEqual(
			[(str(d.day_date), d.title) for d in trip.itinerary],
			[
				("2027-01-10", "Arrive in Madikeri"),
				("2027-01-11", "Abbey Falls"),
				("2027-01-12", "Leave after breakfast"),
			],
		)
		self.assertEqual(trip.itinerary_intro, "Coffee estates and waterfalls.")
		trip.itinerary[1].title = "Dubare elephant camp"
		trip.save()
		package.reload()
		self.assertEqual(package.days[1].title, "Abbey Falls")
		self.assertEqual(len(package.days), 3)

	def test_fixed_price_quote(self):
		package = self.package()
		quote = self.quote([])
		fill_quote(quote.name, package.name)
		quote.reload()
		self.assertEqual(quote.package, package.name)
		self.assertEqual(len(quote.lines), 1)
		# 2 adults and 2 children at 8000 each, with no margin on top
		self.assertEqual(quote.standard_sell, 32000)
		self.assertEqual(quote.standard_per_person, 8000)

	def test_package_line_follows_head_count(self):
		quote = self.quote([])
		fill_quote(quote.name, self.package().name)
		quote.reload()
		quote.adults, quote.children = 3, 0
		quote.save()
		self.assertEqual(quote.lines[0].qty, 3)
		self.assertEqual(quote.standard_sell, 24000)

	def test_quote_from_supplier_rates(self):
		package = self.package(
			pricing="From supplier rates",
			inclusions=[
				{"service_type": "Room", "description": "Deluxe room", "supplier": self.hotel, "qty": 2},
				{"service_type": "Guide per day", "description": "Local guide", "day": 2},
			],
		)
		quote = self.quote([])
		result = fill_quote(quote.name, package.name)
		self.assertEqual(result["to_price"], ["Local guide"])
		quote.reload()
		room, guide = quote.lines
		self.assertEqual((room.price_source, room.unit_cost, room.qty), ("Rate contract", 4500, 2))
		self.assertEqual(str(guide.service_date), "2027-01-11")
		self.assertEqual(guide.price_source, "By hand")
		package.reload()
		self.assertEqual(len(package.inclusions), 2)

	def test_other_agency_cannot_see_or_use_package(self):
		package = self.package()
		frappe.set_user("Administrator")
		other = make_user("staff.pk2@example.com")
		other_agency = make_agency("Packages Agency 2", make_user("owner.pk2@example.com"), other).name
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Tour Package", "read", package.name))
		self.assertNotIn(package.name, frappe.get_list("Tour Package", pluck="name"))
		frappe.set_user(self.staff)
		trip = self.trip()
		frappe.set_user("Administrator")
		frappe.db.set_value("Tour Package", package.name, "agency", other_agency)
		frappe.set_user(self.staff)
		with self.assertRaises(frappe.PermissionError):
			fill_trip(trip.name, package.name)

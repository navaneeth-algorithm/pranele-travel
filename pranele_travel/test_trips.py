import frappe

from pranele_travel.pranele_travel.doctype.travel_quote.travel_quote import new_version, set_status
from pranele_travel.test_quotes import QuoteTestCase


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
		from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import make_agency
		from pranele_travel.test_roles import make_user

		other = make_user("staff.tr2@example.com")
		make_agency("Trips Agency 2", make_user("owner.tr2@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Trip", "read", trip))
		frappe.set_user(self.staff)
		self.assertTrue(frappe.has_permission("Trip", "read", trip))
